"""Dedup/cooldown decisions, kept pure so they are easy to test."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from analysis.types import SEVERITY_ORDER


def dedup_key(baby_id: Optional[int], device_id: Optional[str], category: str, rule_ids: list[str]) -> str:
    if category == "health":
        # one alert per direction/metric family, so WARN -> CRIT escalates the same alert
        families = sorted({r.rsplit("_", 1)[0] for r in rule_ids}) or ["ML_TREND"]
        return f"baby:{baby_id}:health:{'+'.join(families)}"
    return f"{category}:{device_id or baby_id}"


def should_notify(existing_severity: Optional[str], new_severity: str,
                  last_notified_at: Optional[datetime], now: datetime, cooldown_s: float) -> bool:
    """New alert -> notify. Same alert -> notify only if severity went up or cooldown passed."""
    if existing_severity is None:
        return True
    if SEVERITY_ORDER[new_severity] > SEVERITY_ORDER[existing_severity]:
        return True
    if last_notified_at is None:
        return True
    return (now - last_notified_at).total_seconds() >= cooldown_s
