"""Alert manager: open -> acknowledged -> resolved, dedup/cooldown, escalation of unacknowledged critical alerts."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis.rules.config import load_config
from analysis.types import SEVERITY_ORDER, AnalysisResult
from notifications.dedup import dedup_key, should_notify

from ..config import Settings
from ..db.models import Alert, AuditLog, Baby, Device
from ..ws.manager import ConnectionManager
from .notifier import Notifier

log = logging.getLogger(__name__)
MAX_ESCALATIONS = 5

TITLE = {
    "TEMP_LOW": "Low skin temperature", "TEMP_HIGH": "High skin temperature",
    "HR_LOW": "Low heart rate", "HR_HIGH": "High heart rate",
    "TEMP_RISE": "Skin temperature rising fast", "TEMP_FALL": "Skin temperature falling fast",
    "ML_TREND": "Unusual pattern",
}


def alert_dict(a: Alert) -> dict:
    return {c.name: (v.isoformat() if isinstance(v := getattr(a, c.name), datetime) else v)
            for c in Alert.__table__.columns}


class AlertManager:
    def __init__(self, settings: Settings, notifier: Notifier, ws: ConnectionManager):
        self.s = settings
        self.notifier = notifier
        self.ws = ws
        self._invalid_streak: dict[str, int] = {}

    def _open(self, db: Session, key: str) -> Optional[Alert]:
        return db.scalar(select(Alert).where(Alert.dedup_key == key, Alert.state != "resolved")
                         .order_by(Alert.id.desc()))

    def _last_resolved(self, db: Session, key: str) -> Optional[Alert]:
        return db.scalar(select(Alert).where(Alert.dedup_key == key, Alert.state == "resolved")
                         .order_by(Alert.id.desc()))

    async def _emit(self, db: Session, alert: Alert, notify: bool, event: str = "alert",
                    now: Optional[datetime] = None) -> None:
        db.add(AuditLog(actor="system", action=f"alert_{event}", baby_id=alert.baby_id,
                        data={"alert_id": alert.id, "state": alert.state, "severity": alert.severity,
                              "notified": notify, "key": alert.dedup_key}))
        db.commit()
        if alert.baby_id:
            await self.ws.broadcast(alert.baby_id, "alert", alert_dict(alert))
        if notify:
            await self.notifier.send_alert(db, alert)
            alert.last_notified_at = now or datetime.now(timezone.utc)   # event time, so cooldowns use one clock
            db.commit()

    # ---- health ---------------------------------------------------------------------------
    async def on_analysis(self, db: Session, baby: Baby, device: Device, analysis_id: int,
                          r: AnalysisResult, now: datetime) -> Optional[Alert]:
        await self._track_sensor(db, baby, device, r, now)
        if r.quality.overall == "invalid":
            return None
        if r.severity == "normal":
            if r.quality.overall == "valid":
                await self._count_normal(db, baby.id, now)
            return None
        rule_ids = r.rule_ids or ["ML_TREND"]
        key = dedup_key(baby.id, device.id, "health", rule_ids)
        family = key.split(":")[-1].split("+")[0]
        title = TITLE.get(family, "Unusual readings")
        recs_en = " ".join(x["en"] for x in r.recommendations)
        recs_ar = " ".join(x["ar"] for x in r.recommendations)
        existing = self._open(db, key)
        if existing:
            prev_sev = existing.severity
            escalated = SEVERITY_ORDER[r.severity] > SEVERITY_ORDER[prev_sev]
            if escalated:
                existing.severity = r.severity
                existing.state = "open"
                existing.acknowledged_at = None
            existing.rule_ids, existing.analysis_id = rule_ids, analysis_id
            existing.temperature_c, existing.heart_rate_bpm = r.temperature_c, r.heart_rate_bpm
            existing.message_en, existing.message_ar = r.explanation_en, r.explanation_ar
            existing.recommendation_en, existing.recommendation_ar = recs_en, recs_ar
            existing.last_seen_at, existing.normal_streak = now, 0
            notify = existing.state == "open" and should_notify(
                prev_sev, r.severity, existing.last_notified_at, now, self.s.alert_cooldown_seconds)
            db.commit()
            if notify or escalated:
                await self._emit(db, existing, notify, "updated", now)
            return existing
        recent = self._last_resolved(db, key)
        notify = should_notify(recent.severity if recent else None, r.severity,
                               recent.last_notified_at if recent else None, now, self.s.alert_cooldown_seconds)
        alert = Alert(baby_id=baby.id, device_id=device.id, analysis_id=analysis_id, category="health",
                      severity=r.severity, dedup_key=key, title=title, rule_ids=rule_ids,
                      temperature_c=r.temperature_c, heart_rate_bpm=r.heart_rate_bpm,
                      message_en=r.explanation_en, message_ar=r.explanation_ar,
                      recommendation_en=recs_en, recommendation_ar=recs_ar, created_at=now, last_seen_at=now,
                      # inside the cooldown the new alert inherits the last push time, so updates don't re-notify
                      last_notified_at=None if notify or recent is None else recent.last_notified_at)
        db.add(alert)
        db.commit()
        await self._emit(db, alert, notify, "created", now)
        return alert

    async def _count_normal(self, db: Session, baby_id: int, now: datetime) -> None:
        alerts = db.scalars(select(Alert).where(Alert.baby_id == baby_id, Alert.category == "health",
                                                Alert.state != "resolved")).all()
        for a in alerts:
            a.normal_streak += 1
            if a.normal_streak >= self.s.resolve_after_normal_readings:
                a.state, a.resolved_at, a.resolved_reason = "resolved", now, "readings_back_to_normal"
                db.commit()
                await self._emit(db, a, False, "resolved")
        db.commit()

    # ---- sensor ---------------------------------------------------------------------------
    async def _track_sensor(self, db: Session, baby: Baby, device: Device, r: AnalysisResult, now: datetime) -> None:
        key = dedup_key(baby.id, device.id, "sensor", [])
        if r.quality.overall == "invalid":
            n = self._invalid_streak.get(device.id, 0) + 1
            self._invalid_streak[device.id] = n
            need = int(load_config().quality["sensor_alert_after_invalid_readings"])
            if n >= need and self._open(db, key) is None:
                msg = r.sensor_message or {"en": "", "ar": ""}
                a = Alert(baby_id=baby.id, device_id=device.id, category="sensor", severity="warning",
                          dedup_key=key, title="Sensor problem", rule_ids=[], message_en=msg["en"],
                          message_ar=msg["ar"], recommendation_en=msg["en"], recommendation_ar=msg["ar"],
                          temperature_c=r.temperature_c, heart_rate_bpm=r.heart_rate_bpm,
                          created_at=now, last_seen_at=now)
                db.add(a); db.commit()
                await self._emit(db, a, True, "created", now)
        else:
            self._invalid_streak[device.id] = 0
            a = self._open(db, key)
            if a:
                a.state, a.resolved_at, a.resolved_reason = "resolved", now, "sensor_ok"
                db.commit()
                await self._emit(db, a, False, "resolved")

    # ---- device offline -------------------------------------------------------------------
    async def on_device_offline(self, db: Session, device: Device, now: datetime, source: str) -> None:
        key = dedup_key(device.baby_id, device.id, "device_offline", [])
        if self._open(db, key):
            return
        secs = int((now - device.last_seen_at).total_seconds()) if device.last_seen_at else None
        en = (f"No data from the monitor for {secs} seconds." if secs else "The monitor went offline.") + \
             " Check that it is powered, in Wi-Fi range, and that the sensor is attached."
        ar = (f"لا توجد بيانات من جهاز المراقبة منذ {secs} ثانية." if secs else "جهاز المراقبة غير متصل.") + \
             " تأكد أنه يعمل وضمن نطاق الواي فاي وأن الحساس مثبت."
        a = Alert(baby_id=device.baby_id, device_id=device.id, category="device_offline", severity="warning",
                  dedup_key=key, title="Monitor disconnected", rule_ids=[], message_en=en, message_ar=ar,
                  recommendation_en=en, recommendation_ar=ar, created_at=now, last_seen_at=now)
        db.add(a); db.commit()
        await self._emit(db, a, True, "created", now)

    async def on_device_online(self, db: Session, device: Device, now: datetime) -> None:
        a = self._open(db, dedup_key(device.baby_id, device.id, "device_offline", []))
        if a:
            a.state, a.resolved_at, a.resolved_reason = "resolved", now, "device_back_online"
            db.commit()
            await self._emit(db, a, False, "resolved")

    # ---- user actions & escalation ----------------------------------------------------------
    async def acknowledge(self, db: Session, alert: Alert, user_id: int) -> Alert:
        if alert.state == "open":
            alert.state, alert.acknowledged_at, alert.acknowledged_by = "acknowledged", datetime.now(timezone.utc), user_id
            db.commit()
            db.add(AuditLog(actor=f"user:{user_id}", action="alert_acknowledged", baby_id=alert.baby_id,
                            data={"alert_id": alert.id}))
            await self._emit(db, alert, False, "acknowledged")
        return alert

    async def resolve(self, db: Session, alert: Alert, user_id: int) -> Alert:
        if alert.state != "resolved":
            alert.state, alert.resolved_at, alert.resolved_reason = "resolved", datetime.now(timezone.utc), f"user:{user_id}"
            db.commit()
            await self._emit(db, alert, False, "resolved")
        return alert

    async def escalation_tick(self, db: Session, now: datetime) -> int:
        due = db.scalars(select(Alert).where(Alert.state == "open", Alert.severity == "critical")).all()
        n = 0
        for a in due:
            ref = a.last_notified_at or a.created_at
            if a.escalation_count < MAX_ESCALATIONS and (now - ref).total_seconds() >= self.s.escalation_after_seconds:
                a.escalation_count += 1
                db.commit()
                await self._emit(db, a, True, "escalated", now)
                n += 1
        return n
