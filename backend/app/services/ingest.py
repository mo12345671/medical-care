"""MQTT message pipeline: validate -> store -> analyse -> alert -> broadcast. Never raises on bad input."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timezone
from typing import Optional

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from analysis.engine import AnalysisEngine
from analysis.explain import llm
from analysis.types import AnalysisResult, BabyContext, Sample

from ..config import Settings
from ..db.models import Alert, Analysis, AuditLog, Baby, Device, DeviceStatusEvent, IngestError, Reading
from ..db.session import Database
from ..schemas.telemetry import Telemetry, parse_status, topic_parts
from ..ws.manager import ConnectionManager
from .alerts import AlertManager

log = logging.getLogger(__name__)


def reading_dict(r: Reading) -> dict:
    return {"id": r.id, "device_id": r.device_id, "baby_id": r.baby_id, "seq": r.seq, "ts": r.ts.isoformat(),
            "temperature_c": r.temperature_c, "heart_rate_bpm": r.heart_rate_bpm,
            "hr_signal_quality": r.hr_signal_quality, "temp_sensor_ok": r.temp_sensor_ok,
            "hr_sensor_ok": r.hr_sensor_ok, "quality": r.quality, "temp_status": r.temp_status,
            "hr_status": r.hr_status, "gap_before": r.gap_before}


def to_sample(r: Reading) -> Sample:
    return Sample(r.ts, r.temperature_c, r.heart_rate_bpm, r.hr_signal_quality, r.temp_sensor_ok,
                  r.hr_sensor_ok, r.temp_status, r.hr_status, r.seq)  # type: ignore[arg-type]


def baby_context(b: Baby, today: Optional[date] = None) -> BabyContext:
    today = today or datetime.now(timezone.utc).date()
    return BabyContext(b.id, max(0, (today - b.birth_date).days), b.gestational_age_weeks, b.name)


class IngestService:
    def __init__(self, db: Database, settings: Settings, engine: AnalysisEngine,
                 alerts: AlertManager, ws: ConnectionManager):
        self.db, self.s, self.engine, self.alerts, self.ws = db, settings, engine, alerts, ws
        self._lock = asyncio.Lock()          # one message at a time keeps seq/gap logic simple
        self.stats = {"accepted": 0, "rejected": 0, "duplicates": 0}

    async def handle(self, topic: str, payload: bytes, received_at: Optional[datetime] = None) -> str:
        received_at = received_at or datetime.now(timezone.utc)
        async with self._lock:
            try:
                parts = topic_parts(topic)
                if parts is None:
                    return self._reject(topic, payload, "unknown topic")
                device_id, kind = parts
                if kind == "telemetry":
                    return await self._telemetry(device_id, topic, payload, received_at)
                if kind == "status":
                    return await self._status(device_id, topic, payload, received_at)
                return "ignored"
            except Exception as exc:  # last-resort guard: a bad message must never kill the consumer
                log.exception("ingest failure")
                return self._reject(topic, payload, f"internal error: {exc}")

    def _reject(self, topic: str, payload: bytes, error: str) -> str:
        self.stats["rejected"] += 1
        log.warning("rejected message on %s: %s", topic, error[:300])
        with self.db.session() as db:
            db.add(IngestError(topic=topic[:255], payload=payload.decode("utf-8", "replace")[:4000], error=error[:4000]))
            db.commit()
        return "rejected"

    def _device(self, db: Session, device_id: str) -> Device:
        dev = db.get(Device, device_id)
        if dev is None:
            dev = Device(id=device_id, label=device_id)
            db.add(dev); db.flush()
            log.info("new device %s registered (unassigned)", device_id)
        return dev

    async def _status(self, device_id: str, topic: str, payload: bytes, now: datetime) -> str:
        try:
            st = parse_status(payload)
        except (ValidationError, ValueError) as exc:
            return self._reject(topic, payload, f"invalid status: {exc}")
        with self.db.session() as db:
            dev = self._device(db, device_id)
            if st.fw_version:
                dev.fw_version = st.fw_version
            changed = dev.online != (st.status == "online")
            dev.online = st.status == "online"
            db.add(DeviceStatusEvent(device_id=device_id, status=st.status, source="mqtt_status", at=now))
            db.commit()
            if dev.baby_id:
                await self.ws.broadcast(dev.baby_id, "status", {"device_id": device_id, "online": dev.online})
            if changed and st.status == "offline" and dev.baby_id:
                await self.alerts.on_device_offline(db, dev, now, "mqtt_status")
            elif st.status == "online":
                await self.alerts.on_device_online(db, dev, now)
        return st.status

    async def _telemetry(self, device_id: str, topic: str, payload: bytes, now: datetime) -> str:
        try:
            data = json.loads(payload)
        except (ValueError, UnicodeDecodeError) as exc:
            return self._reject(topic, payload, f"malformed JSON: {exc}")
        try:
            t = Telemetry.model_validate(data)
        except ValidationError as exc:
            return self._reject(topic, payload, f"schema: {exc.errors(include_url=False)}")
        if t.device_id != device_id:
            return self._reject(topic, payload, f"device_id {t.device_id!r} does not match topic {device_id!r}")

        with self.db.session() as db:
            dev = self._device(db, device_id)
            if db.scalar(select(Reading.id).where(Reading.device_id == device_id, Reading.seq == t.seq)):
                self.stats["duplicates"] += 1
                return "duplicate"
            gap = 0
            if dev.last_seq is not None and t.seq > dev.last_seq + 1:
                gap = t.seq - dev.last_seq - 1
            if dev.last_seq is None or t.seq > dev.last_seq or t.seq < (dev.last_seq or 0) - 1000:
                dev.last_seq = t.seq   # big backwards jump = device reboot, restart counting
            was_online = dev.online
            dev.online, dev.last_seen_at, dev.fw_version = True, now, t.fw_version

            baby = db.get(Baby, dev.baby_id) if dev.baby_id else None
            history: list[Sample] = []
            if baby:
                rows = db.scalars(select(Reading).where(Reading.baby_id == baby.id, Reading.ts < t.ts)
                                  .order_by(Reading.ts.desc()).limit(self.s.history_readings)).all()
                history = [to_sample(r) for r in reversed(rows)]
            sample = Sample(t.ts, t.temperature_c, t.heart_rate_bpm, t.hr_signal_quality,
                            t.temp_sensor_ok, t.hr_sensor_ok, seq=t.seq)
            ctx = baby_context(baby) if baby else None
            result: Optional[AnalysisResult] = None
            if ctx:
                result = self.engine.analyze(sample, history, ctx, now, gap)
                q = result.quality
            else:
                _, q = self.engine.tag(sample, history, now, gap)
            reading = Reading(device_id=device_id, baby_id=dev.baby_id, seq=t.seq, ts=t.ts, received_at=now,
                              temperature_c=t.temperature_c, heart_rate_bpm=t.heart_rate_bpm,
                              hr_signal_quality=t.hr_signal_quality, temp_sensor_ok=t.temp_sensor_ok,
                              hr_sensor_ok=t.hr_sensor_ok, fw_version=t.fw_version, quality=q.overall,
                              temp_status=q.temp_status, hr_status=q.hr_status, gap_before=gap)
            db.add(reading)
            db.commit()
            self.stats["accepted"] += 1
            if not was_online:
                db.add(DeviceStatusEvent(device_id=device_id, status="online", source="data", at=now)); db.commit()
                await self.alerts.on_device_online(db, dev, now)
            if not (baby and result and ctx):
                return "stored_unassigned"

            analysis = Analysis(reading_id=reading.id, baby_id=baby.id, ts=t.ts, quality=q.overall,
                                quality_issues=q.issues, severity=result.severity, rule_ids=result.rule_ids,
                                rule_group=result.rules.group_id, ml_available=result.ml.available,
                                ml_score=result.ml.score, ml_flagged=result.ml.flagged, ml_raised=result.ml_raised,
                                trend=result.trend, recommendations=result.recommendations,
                                explanation_en=result.explanation_en, explanation_ar=result.explanation_ar)
            db.add(analysis); db.commit()
            db.add(AuditLog(actor=f"device:{device_id}", action="analysis", baby_id=baby.id, data={
                "analysis_id": analysis.id, "input": reading_dict(reading), "age_days": ctx.age_days,
                "gestational_age_weeks": ctx.gestational_age_weeks, "quality": q.overall, "issues": q.issues,
                "rule_group": result.rules.group_id, "rule_hits": [h.__dict__ for h in result.rules.hits],
                "ml": result.ml.__dict__, "ml_raised": result.ml_raised, "final_severity": result.severity,
                "text_en": result.explanation_en, "text_ar": result.explanation_ar}))
            db.commit()
            await self.ws.broadcast(baby.id, "reading", reading_dict(reading))
            await self.ws.broadcast(baby.id, "analysis", analysis_dict(analysis))
            alert = await self.alerts.on_analysis(db, baby, dev, analysis.id, result, now)
            if result.severity != "normal" and llm.enabled():
                # template already sent; LLM text is attached later and never delays the alert
                asyncio.create_task(self._attach_llm(analysis.id, alert.id if alert else None, result, ctx.age_days))
        return "accepted"

    async def _attach_llm(self, analysis_id: int, alert_id: Optional[int], result: AnalysisResult, age: int) -> None:
        text = await llm.explain(result, age)
        with self.db.session() as db:
            a = db.get(Analysis, analysis_id)
            if a is None:
                return
            db.add(AuditLog(actor="system", action="llm_explanation", baby_id=a.baby_id,
                            data={"analysis_id": analysis_id, "accepted": text is not None, "text": text}))
            if text:
                a.explanation_en, a.explanation_ar, a.explanation_source = text["en"], text["ar"], "llm"
                if alert_id and (al := db.get(Alert, alert_id)):
                    al.message_en, al.message_ar = text["en"], text["ar"]
            db.commit()
            if text:
                await self.ws.broadcast(a.baby_id, "analysis_explained", analysis_dict(a))


def analysis_dict(a: Analysis) -> dict:
    return {c.name: (v.isoformat() if isinstance(v := getattr(a, c.name), datetime) else v)
            for c in Analysis.__table__.columns}
