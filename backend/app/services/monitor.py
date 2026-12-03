"""Background loops: device offline detection and critical-alert escalation."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from ..config import Settings
from ..db.models import Device, DeviceStatusEvent
from ..db.session import Database
from ..ws.manager import ConnectionManager
from .alerts import AlertManager

log = logging.getLogger(__name__)


async def check_offline(db_: Database, s: Settings, alerts: AlertManager, ws: ConnectionManager,
                        now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    n = 0
    with db_.session() as db:
        for dev in db.scalars(select(Device).where(Device.online.is_(True))).all():
            if dev.last_seen_at and (now - dev.last_seen_at).total_seconds() > s.offline_after_seconds:
                dev.online = False
                db.add(DeviceStatusEvent(device_id=dev.id, status="offline", source="timeout", at=now))
                db.commit()
                if dev.baby_id:
                    await ws.broadcast(dev.baby_id, "status", {"device_id": dev.id, "online": False})
                    await alerts.on_device_offline(db, dev, now, "timeout")
                n += 1
    return n


async def run_loops(db_: Database, s: Settings, alerts: AlertManager, ws: ConnectionManager,
                    stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await check_offline(db_, s, alerts, ws)
            with db_.session() as db:
                await alerts.escalation_tick(db, datetime.now(timezone.utc))
        except Exception:
            log.exception("monitor loop error")
        try:
            await asyncio.wait_for(stop.wait(), timeout=5)
        except asyncio.TimeoutError:
            pass
