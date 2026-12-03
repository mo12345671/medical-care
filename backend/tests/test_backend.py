"""Ingest pipeline, malformed messages, alerts (dedup/escalation/offline), REST and WebSocket."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from analysis.engine import AnalysisEngine
from app.config import Settings
from app.db.models import Alert, Analysis, AuditLog, Device, IngestError, Reading
from app.main import create_app
from app.seed import DEMO_EMAIL, DEMO_PASSWORD
from app.services.monitor import check_offline
from notifications import message
from notifications.dedup import dedup_key, should_notify

SAMPLES = Path(__file__).resolve().parents[2] / "tools" / "sample_messages"
NOW = datetime.now(timezone.utc).replace(microsecond=0)


@pytest.fixture
def app(tmp_path):
    s = Settings(database_url=f"sqlite:///{(tmp_path / 't.db').as_posix()}", mqtt_enabled=False, seed_demo=True,
                 firebase_credentials_path="", telegram_enabled=False, escalation_after_seconds=60,
                 alert_cooldown_seconds=300, offline_after_seconds=30, jwt_secret="test-secret",
                 demo_password="")   # tests use the built-in password, never the one in .env
    return create_app(s, engine=AnalysisEngine(model=None), start_background=False)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def token(client):
    r = client.post("/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD})
    assert r.status_code == 200
    return r.json()["access_token"]


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def msg(seq, temp=36.5, hr=140, q=0.85, dev="device01", ts=None, **kw):
    p = {"device_id": dev, "seq": seq, "ts": (ts or NOW + timedelta(seconds=5 * seq)).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "temperature_c": temp, "heart_rate_bpm": hr, "hr_signal_quality": q, "temp_sensor_ok": True,
         "hr_sensor_ok": True, "fw_version": "0.1.0"}
    p.update(kw)
    return f"baby-monitor/{dev}/telemetry", json.dumps(p).encode()


def feed(app, items, received=None):
    loop = asyncio.new_event_loop()
    try:
        out = []
        for i, (topic, payload) in enumerate(items):
            rec = received or (NOW + timedelta(seconds=5 * i))
            out.append(loop.run_until_complete(app.state.ingest.handle(topic, payload, rec)))
        return out
    finally:
        loop.close()


def count(app, model, *where):
    with app.state.db.session() as db:
        return db.scalar(select(func.count()).select_from(model).where(*where))


# ---- malformed / validation --------------------------------------------------------------
@pytest.mark.parametrize("fname,expected", [
    ("01_normal.json", "accepted"), ("02_borderline.json", "accepted"), ("03_abnormal.json", "accepted"),
    ("04_sensor_fault.json", "accepted"), ("05_missing_fields.json", "rejected"), ("06_malformed.json", "rejected"),
    ("07_impossible_values.json", "accepted"), ("08_low_signal_quality.json", "accepted"),
])
def test_sample_messages(app, fname, expected):
    assert feed(app, [("baby-monitor/device01/telemetry", (SAMPLES / fname).read_bytes())])[0] == expected


@pytest.mark.parametrize("topic,payload,why", [
    ("baby-monitor/device01/telemetry", b"\xff\xfe not utf8", "binary"),
    ("baby-monitor/device01/telemetry", b"[]", "not an object"),
    ("baby-monitor/device01/telemetry", b'{"device_id":"device01"}', "missing fields"),
    ("baby-monitor/device01/telemetry", msg(-4)[1], "negative seq"),
    ("baby-monitor/device01/telemetry", msg(1, hr="fast")[1], "wrong type"),
    ("baby-monitor/device02/telemetry", msg(1)[1], "topic/device mismatch"),
    ("baby-monitor/device01/telemetry", json.dumps({**json.loads(msg(1)[1]), "ts": "2026-12-02T18:30:05"}).encode(), "naive ts"),
    ("wrong/topic", b"{}", "unknown topic"),
    ("baby-monitor/device01/status", b"maybe", "bad status"),
])
def test_malformed_messages_rejected_and_logged(app, topic, payload, why):
    assert feed(app, [(topic, payload)])[0] == "rejected", why
    assert count(app, IngestError) == 1


def test_bad_messages_do_not_stop_pipeline(app):
    res = feed(app, [("baby-monitor/device01/telemetry", b"{{"), msg(1), ("baby-monitor/device01/telemetry", b"null"), msg(2)])
    assert res == ["rejected", "accepted", "rejected", "accepted"]
    assert count(app, Reading) == 2


def test_duplicates_dropped_and_gaps_recorded(app):
    res = feed(app, [msg(1), msg(1), msg(2), msg(6)])
    assert res == ["accepted", "duplicate", "accepted", "accepted"]
    with app.state.db.session() as db:
        r = db.scalar(select(Reading).where(Reading.seq == 6))
        assert r.gap_before == 3 and r.quality == "questionable"


def test_unassigned_device_stored_without_analysis(app):
    assert feed(app, [msg(1, dev="newdev")])[0] == "stored_unassigned"
    assert count(app, Analysis) == 0
    with app.state.db.session() as db:
        assert db.get(Device, "newdev").baby_id is None


# ---- analysis + alerts --------------------------------------------------------------------
def test_sustained_fever_creates_one_critical_alert_and_notifies_once(app):
    feed(app, [msg(i, temp=38.6) for i in range(1, 15)])
    with app.state.db.session() as db:
        alerts = db.scalars(select(Alert).where(Alert.category == "health")).all()
        assert len(alerts) == 1
        a = alerts[0]
        assert a.severity == "critical" and a.state == "open" and "TEMP_HIGH_CRIT" in a.rule_ids
        assert db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == "analysis")) == 14
    sent = [n for n in app.state.notifier.sent if n.category == "health"]
    # critical rule (20 s) fires before the warning rule (30 s): exactly one push, no spam for the rest
    assert [n.severity for n in sent] == ["critical"]
    crit = sent[-1]
    assert message.EMERGENCY_LINE["en"] in crit.body
    assert "38.6" in crit.body and "UTC" in crit.body


def test_alert_auto_resolves_after_normal_readings(app):
    feed(app, [msg(i, temp=38.6) for i in range(1, 10)] + [msg(i, temp=36.5) for i in range(10, 25)])
    with app.state.db.session() as db:
        a = db.scalar(select(Alert).where(Alert.category == "health"))
        assert a.state == "resolved" and a.resolved_reason == "readings_back_to_normal"


def test_cooldown_blocks_repeat_notification_after_resolve(app):
    # a 2 C step is held back 30 s by the impossible-jump check, so each phase needs > 6 readings
    seq = [msg(i, temp=38.6) for i in range(1, 10)] + [msg(i, temp=36.5) for i in range(10, 25)] + \
          [msg(i, temp=38.6) for i in range(25, 45)]
    feed(app, seq)
    with app.state.db.session() as db:
        assert db.scalar(select(func.count()).select_from(Alert).where(Alert.category == "health")) == 2
    sent = [n for n in app.state.notifier.sent if n.category == "health"]
    assert len(sent) == 1   # second episode inside the cooldown is recorded but not pushed again


def test_sensor_fault_creates_sensor_alert_not_health(app):
    feed(app, [msg(i, temp=None, hr=None, q=0.0, temp_sensor_ok=False, hr_sensor_ok=False) for i in range(1, 6)])
    with app.state.db.session() as db:
        cats = [a.category for a in db.scalars(select(Alert)).all()]
    assert cats == ["sensor"]


def test_escalation_of_unacknowledged_critical(app):
    feed(app, [msg(i, temp=38.6) for i in range(1, 12)])
    loop = asyncio.new_event_loop()
    with app.state.db.session() as db:
        n = loop.run_until_complete(app.state.alerts.escalation_tick(db, datetime.now(timezone.utc) + timedelta(minutes=5)))
        a = db.scalar(select(Alert).where(Alert.severity == "critical"))
        assert n == 1 and a.escalation_count == 1
        loop.run_until_complete(app.state.alerts.acknowledge(db, a, 1))
        assert loop.run_until_complete(app.state.alerts.escalation_tick(db, datetime.now(timezone.utc) + timedelta(minutes=20))) == 0
    loop.close()
    assert app.state.notifier.sent[-1].title.startswith("REMINDER 1")


def test_offline_detection_and_recovery(app):
    feed(app, [msg(1)])
    loop = asyncio.new_event_loop()
    s = app.state.alerts.s
    n = loop.run_until_complete(check_offline(app.state.db, s, app.state.alerts, app.state.ws,
                                              now=NOW + timedelta(seconds=120)))
    assert n == 1
    with app.state.db.session() as db:
        a = db.scalar(select(Alert).where(Alert.category == "device_offline"))
        assert a.state == "open"
    loop.close()
    feed(app, [msg(2)], received=NOW + timedelta(seconds=130))
    with app.state.db.session() as db:
        assert db.scalar(select(Alert).where(Alert.category == "device_offline")).state == "resolved"


def test_last_will_offline_status_creates_alert(app):
    feed(app, [msg(1), ("baby-monitor/device01/status", b"offline")])
    assert count(app, Alert, Alert.category == "device_offline") == 1


def test_dedup_helpers():
    assert dedup_key(1, "d", "health", ["TEMP_HIGH_WARN"]) == dedup_key(1, "d", "health", ["TEMP_HIGH_CRIT", "TEMP_HIGH_WARN"])
    assert dedup_key(1, "d", "health", ["TEMP_HIGH_WARN"]) != dedup_key(1, "d", "health", ["HR_LOW_WARN"])
    t = NOW
    assert should_notify(None, "warning", None, t, 300)
    assert should_notify("warning", "critical", t, t, 300)
    assert not should_notify("warning", "warning", t, t + timedelta(seconds=10), 300)
    assert should_notify("warning", "warning", t, t + timedelta(seconds=301), 300)


# ---- REST ----------------------------------------------------------------------------------
def test_auth_required(client):
    assert client.get("/babies").status_code == 401
    assert client.get("/babies", headers=H("garbage")).status_code == 401


def test_register_login_and_baby_crud(client):
    r = client.post("/auth/register", json={"email": "a@b.co", "password": "longpassword", "language": "ar"})
    assert r.status_code == 201
    tok = r.json()["access_token"]
    assert client.post("/auth/register", json={"email": "a@b.co", "password": "longpassword"}).status_code == 409
    assert client.post("/auth/login", json={"email": "a@b.co", "password": "wrong-pass"}).status_code == 401
    b = client.post("/babies", headers=H(tok), json={"name": "Lina", "birth_date": str(NOW.date() - timedelta(days=4)),
                                                     "gestational_age_weeks": 35}).json()
    assert b["age_days"] == 4 and b["preterm"] and b["rule_group"] == "preterm_0_28"
    assert client.patch(f"/babies/{b['id']}", headers=H(tok), json={"name": "Lina S"}).json()["name"] == "Lina S"
    assert client.get("/babies/1", headers=H(tok)).status_code == 404   # demo user's baby: not accessible


def test_readings_analyses_alerts_ack_flow(app, client, token):
    feed(app, [msg(i, temp=38.6) for i in range(1, 12)])
    start = (NOW - timedelta(minutes=1)).isoformat()
    end = (NOW + timedelta(minutes=5)).isoformat()   # test readings are timestamped slightly in the future
    r = client.get("/babies/1/readings", headers=H(token), params={"start": start, "end": end}).json()
    assert r["count"] == 11 and r["items"][0]["seq"] == 1
    a = client.get("/babies/1/analyses", headers=H(token), params={"start": start, "end": end, "severity": "critical"}).json()
    assert a["count"] > 0
    alerts = client.get("/babies/1/alerts", headers=H(token), params={"state": "open"}).json()["items"]
    aid = alerts[0]["id"]
    assert client.post(f"/alerts/{aid}/acknowledge", headers=H(token)).json()["state"] == "acknowledged"
    assert client.post(f"/alerts/{aid}/resolve", headers=H(token)).json()["state"] == "resolved"
    latest = client.get("/babies/1/latest", headers=H(token)).json()
    assert latest["reading"]["seq"] == 11 and latest["devices"][0]["id"] == "device01"


def test_devices_push_tokens_and_system_info(client, token):
    assert len(client.get("/devices", headers=H(token)).json()) == 9
    assert client.post("/devices", headers=H(token), json={"device_id": "pico-1", "baby_id": 1}).status_code == 201
    r = client.post("/devices/device01/commands", headers=H(token), json={"cmd": "set_interval", "seconds": 2})
    assert r.status_code == 200 and r.json() == {"sent": False}     # no broker in tests
    assert client.post("/push-tokens", headers=H(token), json={"token": "fcm-token-abcdefghij"}).status_code == 204
    info = client.get("/system/info").json()
    assert info["thresholds_clinically_reviewed"] is False
    assert info["thresholds_warning"] == "Thresholds not clinically reviewed"
    assert info["ml_available"] is False and "does not replace" in info["disclaimer"]["en"]


def test_websocket_live_stream(app, client, token):
    with client.websocket_connect(f"/ws/babies/1?token={token}") as ws:
        assert ws.receive_json()["event"] == "hello"
        client.portal.call(app.state.ingest.handle, *msg(1), NOW)   # type: ignore[attr-defined]
        events = {ws.receive_json()["event"] for _ in range(2)}
        assert events == {"reading", "analysis"}


def test_websocket_rejects_bad_token(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/babies/1?token=bad") as ws:
            ws.receive_json()
