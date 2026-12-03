from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, Index)
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TZDateTime(TypeDecorator):
    """Stores UTC; always returns timezone-aware datetimes (SQLite drops tzinfo otherwise)."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):  # type: ignore[no-untyped-def]
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):  # type: ignore[no-untyped-def]
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120), default="")
    language: Mapped[str] = mapped_column(String(5), default="en")
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)


class Baby(Base):
    __tablename__ = "babies"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    birth_date: Mapped[date] = mapped_column(Date)
    gestational_age_weeks: Mapped[float] = mapped_column(Float)
    sex: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    birth_weight_g: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    caregivers: Mapped[list["BabyCaregiver"]] = relationship(back_populates="baby", cascade="all, delete-orphan")


class BabyCaregiver(Base):
    __tablename__ = "baby_caregivers"
    baby_id: Mapped[int] = mapped_column(ForeignKey("babies.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20), default="parent")
    baby: Mapped[Baby] = relationship(back_populates="caregivers")


class Device(Base):
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)   # device_id from MQTT
    baby_id: Mapped[Optional[int]] = mapped_column(ForeignKey("babies.id", ondelete="SET NULL"), nullable=True, index=True)
    label: Mapped[str] = mapped_column(String(120), default="")
    fw_version: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    online: Mapped[bool] = mapped_column(Boolean, default=False)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    last_seq: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    interval_s: Mapped[float] = mapped_column(Float, default=5.0)
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)


class Reading(Base):
    __tablename__ = "readings"
    __table_args__ = (UniqueConstraint("device_id", "seq", name="uq_reading_device_seq"),
                      Index("ix_readings_baby_ts", "baby_id", "ts"))
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    baby_id: Mapped[Optional[int]] = mapped_column(ForeignKey("babies.id", ondelete="SET NULL"), nullable=True)
    seq: Mapped[int] = mapped_column(Integer)
    ts: Mapped[datetime] = mapped_column(TZDateTime())
    received_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    heart_rate_bpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    hr_signal_quality: Mapped[float] = mapped_column(Float)
    temp_sensor_ok: Mapped[bool] = mapped_column(Boolean)
    hr_sensor_ok: Mapped[bool] = mapped_column(Boolean)
    fw_version: Mapped[str] = mapped_column(String(32))
    quality: Mapped[str] = mapped_column(String(15))          # valid | questionable | invalid
    temp_status: Mapped[str] = mapped_column(String(15))
    hr_status: Mapped[str] = mapped_column(String(15))
    gap_before: Mapped[int] = mapped_column(Integer, default=0)


class DeviceStatusEvent(Base):
    __tablename__ = "device_status_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(20))           # mqtt_status | last_will | timeout | data
    at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)


class IngestError(Base):
    __tablename__ = "ingest_errors"
    id: Mapped[int] = mapped_column(primary_key=True)
    topic: Mapped[str] = mapped_column(String(255))
    payload: Mapped[str] = mapped_column(Text)
    error: Mapped[str] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[int] = mapped_column(primary_key=True)
    reading_id: Mapped[int] = mapped_column(ForeignKey("readings.id", ondelete="CASCADE"), index=True)
    baby_id: Mapped[int] = mapped_column(ForeignKey("babies.id", ondelete="CASCADE"))
    ts: Mapped[datetime] = mapped_column(TZDateTime())
    quality: Mapped[str] = mapped_column(String(15))
    quality_issues: Mapped[list[str]] = mapped_column(JSON, default=list)
    severity: Mapped[str] = mapped_column(String(10))
    rule_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    rule_group: Mapped[str] = mapped_column(String(40))
    ml_available: Mapped[bool] = mapped_column(Boolean)
    ml_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ml_flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    ml_raised: Mapped[bool] = mapped_column(Boolean, default=False)
    trend: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    recommendations: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list)
    explanation_en: Mapped[str] = mapped_column(Text)
    explanation_ar: Mapped[str] = mapped_column(Text)
    explanation_source: Mapped[str] = mapped_column(String(10), default="template")  # template | llm
    __table_args__ = (Index("ix_analyses_baby_ts", "baby_id", "ts"),)


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    baby_id: Mapped[Optional[int]] = mapped_column(ForeignKey("babies.id", ondelete="CASCADE"), index=True, nullable=True)
    device_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    analysis_id: Mapped[Optional[int]] = mapped_column(ForeignKey("analyses.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(20))       # health | sensor | device_offline
    severity: Mapped[str] = mapped_column(String(10))
    state: Mapped[str] = mapped_column(String(15), default="open")  # open | acknowledged | resolved
    dedup_key: Mapped[str] = mapped_column(String(200), index=True)
    title: Mapped[str] = mapped_column(String(200))
    rule_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    heart_rate_bpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    message_en: Mapped[str] = mapped_column(Text)
    message_ar: Mapped[str] = mapped_column(Text)
    recommendation_en: Mapped[str] = mapped_column(Text, default="")
    recommendation_ar: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)
    last_notified_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    acknowledged_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(TZDateTime(), nullable=True)
    resolved_reason: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    escalation_count: Mapped[int] = mapped_column(Integer, default=0)
    normal_streak: Mapped[int] = mapped_column(Integer, default=0)


class PushToken(Base):
    __tablename__ = "push_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token: Mapped[str] = mapped_column(String(512), unique=True)
    platform: Mapped[str] = mapped_column(String(10), default="android")
    created_at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(TZDateTime(), default=utcnow, index=True)
    actor: Mapped[str] = mapped_column(String(64))           # system | user:<id> | device:<id>
    action: Mapped[str] = mapped_column(String(40))
    baby_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
