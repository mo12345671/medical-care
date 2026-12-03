"""Sends one alert to every caregiver of the baby (push in their language + optional Telegram)."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from notifications import message
from notifications.fcm import FCMSender
from notifications.telegram import TelegramSender

from ..db.models import Alert, Baby, BabyCaregiver, PushToken, User

log = logging.getLogger(__name__)

REASON_AR = {
    "Low skin temperature": "انخفاض حرارة الجلد", "High skin temperature": "ارتفاع حرارة الجلد",
    "Low heart rate": "انخفاض نبض القلب", "High heart rate": "ارتفاع نبض القلب",
    "Skin temperature rising fast": "حرارة الجلد ترتفع بسرعة", "Skin temperature falling fast": "حرارة الجلد تنخفض بسرعة",
    "Unusual pattern": "نمط غير معتاد", "Sensor problem": "مشكلة في الحساس", "Monitor disconnected": "جهاز المراقبة غير متصل",
}


class Notifier:
    def __init__(self, fcm: FCMSender, telegram: TelegramSender):
        self.fcm = fcm
        self.telegram = telegram
        self.sent: list[message.Notification] = []   # kept for tests and the debug endpoint (last 50)

    async def send_alert(self, db: Session, alert: Alert) -> None:
        baby = db.get(Baby, alert.baby_id) if alert.baby_id else None
        name = baby.name if baby else (alert.device_id or "device")
        rows = db.execute(
            select(User.language, PushToken.token)
            .join(BabyCaregiver, BabyCaregiver.user_id == User.id)
            .join(PushToken, PushToken.user_id == User.id)
            .where(BabyCaregiver.baby_id == alert.baby_id)
        ).all() if alert.baby_id else []
        by_lang: dict[str, list[str]] = {}
        for lang, tok in rows:
            by_lang.setdefault(lang if lang in ("en", "ar") else "en", []).append(tok)
        at = alert.last_seen_at or datetime.now(timezone.utc)
        for lang in by_lang or {"en": []}:
            n = message.build(alert.id, alert.baby_id, name, alert.category, alert.severity,
                              alert.temperature_c, alert.heart_rate_bpm, alert.title if lang == "en" else REASON_AR.get(alert.title, alert.title),
                              alert.recommendation_en if lang == "en" else alert.recommendation_ar,
                              alert.message_en if lang == "en" else alert.message_ar, at, lang, alert.escalation_count)
            self.sent = (self.sent + [n])[-50:]
            bad = await asyncio.to_thread(self.fcm.send, by_lang.get(lang, []), n)
            if bad:
                db.execute(delete(PushToken).where(PushToken.token.in_(bad)))
                db.commit()
            if lang == "en":
                await self.telegram.send(n)
