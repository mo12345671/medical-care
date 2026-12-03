from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT / ".env"), extra="ignore")

    hivemq_host: str = ""
    hivemq_port: int = 8883
    hivemq_username: str = ""
    hivemq_password: str = ""
    mqtt_tls: bool = True
    mqtt_enabled: bool = True

    database_url: str = f"sqlite:///{(ROOT / 'backend' / 'neonatal.db').as_posix()}"
    jwt_secret: str = "dev-only-change-me"
    jwt_expire_minutes: int = 720
    offline_after_seconds: int = 60
    escalation_after_seconds: int = 120
    alert_cooldown_seconds: int = 300
    resolve_after_normal_readings: int = 3
    ml_model_path: str = str(ROOT / "ml" / "models" / "anomaly_model.joblib")
    history_readings: int = 240
    seed_demo: bool = True
    demo_password: str = ""          # empty = built-in password (tests/local only); set it in .env for any public address

    firebase_credentials_path: str = ""
    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    @field_validator("ml_model_path", "database_url", mode="before")
    @classmethod
    def _empty_means_default(cls, v: str, info):  # type: ignore[no-untyped-def]
        if not v:
            return cls.model_fields[info.field_name].default
        if info.field_name == "ml_model_path" and not Path(v).is_absolute():
            return str((ROOT / "backend" / v).resolve())
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
