"""Builds notification content. Every critical message carries the emergency line."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

EMERGENCY_LINE = {
    "en": "If you are worried, contact emergency services or your doctor now. Do not wait for the app.",
    "ar": "إذا كنت قلقاً، اتصل بالإسعاف أو بطبيبك الآن. لا تنتظر التطبيق.",
}
TITLES = {
    ("health", "critical"): {"en": "URGENT: check your baby now", "ar": "عاجل: افحص طفلك الآن"},
    ("health", "warning"): {"en": "Attention: unusual readings", "ar": "تنبيه: قراءات غير معتادة"},
    ("sensor", "warning"): {"en": "Sensor problem", "ar": "مشكلة في الحساس"},
    ("device_offline", "warning"): {"en": "Monitor disconnected", "ar": "جهاز المراقبة غير متصل"},
}


@dataclass
class Notification:
    alert_id: int
    baby_id: Optional[int]
    baby_name: str
    category: str
    severity: str
    title: str
    body: str
    data: dict[str, str] = field(default_factory=dict)


def fmt(v: Optional[float], unit: str, digits: int = 1) -> str:
    return "--" if v is None else f"{v:.{digits}f} {unit}"


def build(alert_id: int, baby_id: Optional[int], baby_name: str, category: str, severity: str,
          temperature_c: Optional[float], heart_rate_bpm: Optional[int], reason: str,
          next_step: str, explanation: str, at: datetime, lang: str = "en", escalation: int = 0) -> Notification:
    title = TITLES.get((category, severity), TITLES[("health", "warning")])[lang]
    if escalation:
        title = ("REMINDER %d: " % escalation if lang == "en" else "تذكير %d: " % escalation) + title
    title = f"{title} ({baby_name})"
    lines = [
        f"Temp (skin): {fmt(temperature_c, '°C')} | HR: {fmt(heart_rate_bpm, 'bpm', 0)}" if lang == "en"
        else f"حرارة الجلد: {fmt(temperature_c, '°م')} | النبض: {fmt(heart_rate_bpm, 'ن/د', 0)}",
        reason, next_step, explanation,
        at.strftime("%Y-%m-%d %H:%M:%S UTC"),
    ]
    if severity == "critical":
        lines.append(EMERGENCY_LINE[lang])
    body = "\n".join(l for l in lines if l)
    data = {"alert_id": str(alert_id), "baby_id": str(baby_id or ""), "category": category,
            "severity": severity, "ts": at.isoformat()}
    return Notification(alert_id, baby_id, baby_name, category, severity, title, body, data)
