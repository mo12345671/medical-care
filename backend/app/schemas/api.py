from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = ""
    language: Literal["en", "ar"] = "en"


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    language: str


class UserPatch(BaseModel):
    full_name: Optional[str] = None
    language: Optional[Literal["en", "ar"]] = None


class BabyIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    birth_date: date
    gestational_age_weeks: float = Field(ge=22, le=44)
    sex: Optional[Literal["female", "male"]] = None
    birth_weight_g: Optional[int] = Field(default=None, ge=300, le=7000)
    notes: str = ""


class BabyPatch(BaseModel):
    name: Optional[str] = None
    birth_date: Optional[date] = None
    gestational_age_weeks: Optional[float] = Field(default=None, ge=22, le=44)
    sex: Optional[Literal["female", "male"]] = None
    birth_weight_g: Optional[int] = None
    notes: Optional[str] = None


class BabyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    birth_date: date
    gestational_age_weeks: float
    sex: Optional[str]
    birth_weight_g: Optional[int]
    notes: str
    age_days: int = 0
    preterm: bool = False
    rule_group: str = ""


class DeviceIn(BaseModel):
    device_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    baby_id: int
    label: str = ""


class DevicePatch(BaseModel):
    baby_id: Optional[int] = None
    label: Optional[str] = None


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    baby_id: Optional[int]
    label: str
    fw_version: Optional[str]
    online: bool
    last_seen_at: Optional[datetime]
    last_seq: Optional[int]
    interval_s: float


class CommandIn(BaseModel):
    cmd: Literal["set_interval", "reboot", "ping"]
    seconds: Optional[float] = Field(default=None, ge=1, le=300)


class PushTokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=512)
    platform: Literal["android", "ios"] = "android"


class Page(BaseModel):
    items: list[dict[str, Any]]
    count: int
