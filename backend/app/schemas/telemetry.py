"""MQTT payload contract. docs/mqtt_schema.json is generated from these models."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

DEVICE_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


class Telemetry(BaseModel):
    model_config = ConfigDict(extra="ignore")

    device_id: str = Field(pattern=DEVICE_ID_PATTERN)
    seq: int = Field(ge=0)
    ts: datetime
    temperature_c: Optional[float] = Field(default=None, ge=-50, le=100)
    heart_rate_bpm: Optional[int] = Field(default=None, ge=0, le=400)
    hr_signal_quality: float = Field(ge=0, le=1)
    temp_sensor_ok: bool
    hr_sensor_ok: bool
    fw_version: str = Field(max_length=32)

    @field_validator("ts")
    @classmethod
    def _aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("ts must include a timezone, e.g. 2026-12-02T18:30:05Z")
        return v.astimezone(timezone.utc)


class DeviceStatus(BaseModel):
    """Payload on baby-monitor/{id}/status. Plain 'online'/'offline' strings are also accepted."""
    model_config = ConfigDict(extra="ignore")

    status: Literal["online", "offline"]
    fw_version: Optional[str] = None
    ts: Optional[datetime] = None


def parse_status(raw: bytes) -> DeviceStatus:
    text = raw.decode("utf-8", errors="replace").strip()
    if text in ("online", "offline"):
        return DeviceStatus(status=text)  # type: ignore[arg-type]
    return DeviceStatus.model_validate_json(text)


def topic_parts(topic: str) -> tuple[str, str] | None:
    """'baby-monitor/device01/telemetry' -> ('device01', 'telemetry')."""
    parts = topic.split("/")
    if len(parts) != 3 or parts[0] != "baby-monitor":
        return None
    return parts[1], parts[2]
