"""Demo data: one parent account and one baby per simulator device (device01..device09)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from analysis.synthetic import SCENARIOS

from .db.models import Baby, BabyCaregiver, Device, User
from .db.session import Database
from .security import hash_password, verify_password

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-password-123"   # tests/local only; set DEMO_PASSWORD in .env before exposing the server


def seed_demo(db_: Database, password: str = "") -> None:
    password = password or DEMO_PASSWORD
    with db_.session() as db:
        existing = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if existing:
            if not verify_password(password, existing.password_hash):   # DEMO_PASSWORD changed in .env
                existing.password_hash = hash_password(password)
                db.commit()
            return
        u = User(email=DEMO_EMAIL, password_hash=hash_password(password), full_name="Demo Parent")
        db.add(u); db.flush()
        today = datetime.now(timezone.utc).date()
        profiles = [(5, 39.0), (12, 40.0), (40, 38.5), (6, 34.0), (20, 35.5), (3, 39.5), (15, 38.0), (60, 40.0), (2, 37.5)]
        for i, sc in enumerate(SCENARIOS):
            age, ga = profiles[i % len(profiles)]
            b = Baby(name=f"Baby {sc.title()}", birth_date=today - timedelta(days=age), gestational_age_weeks=ga,
                     notes=f"simulator scenario: {sc}")
            db.add(b); db.flush()
            db.add(BabyCaregiver(baby_id=b.id, user_id=u.id))
            db.add(Device(id=f"device{i + 1:02d}", baby_id=b.id, label=f"Sim {sc}"))
        db.commit()
