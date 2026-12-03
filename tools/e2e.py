"""End-to-end check: simulator -> HiveMQ -> backend -> DB -> analysis -> alerts/WebSocket.

Needs the backend running (uvicorn app.main:app) with MQTT enabled and the demo seed.
For each scenario it publishes telemetry for the matching demo device through HiveMQ and
then checks, through the REST API, that the final severity / alert is what we expect.

  python tools/e2e.py --api http://localhost:8000 --interval 1
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone

import httpx
from mqtt_common import make_client

from analysis.synthetic import SimDevice

# demo seed: device01..device09 map to scenarios in this order (see backend/app/seed.py)
CASES = [
    ("device01", "normal", "normal", None),
    ("device02", "fever", "critical", "health"),
    ("device03", "hypothermia", "critical", "health"),
    ("device04", "tachycardia", "critical", "health"),
    ("device05", "bradycardia", "critical", "health"),
    ("device07", "dropout", "normal", None),
    ("device09", "spike", "normal", None),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--email", default="demo@example.com")
    ap.add_argument("--password", default="demo-password-123")
    ap.add_argument("--interval", type=float, default=1.0, help="seconds between published messages")
    ap.add_argument("--count", type=int, default=150)
    args = ap.parse_args()

    api = httpx.Client(base_url=args.api, timeout=15)
    tok = api.post("/auth/login", json={"email": args.email, "password": args.password}).json()["access_token"]
    api.headers["Authorization"] = f"Bearer {tok}"
    babies = {d["id"]: d["baby_id"] for d in api.get("/devices").json()}

    client = make_client(f"e2e-{int(time.time())}")
    client.loop_start()
    time.sleep(3)
    start = datetime.now(timezone.utc) - timedelta(seconds=5 * args.count)   # fast-forward: 5 s steps in the past ..
    devs = {d: SimDevice(d, sc, interval_s=5.0, onset_s=60, seed=11) for d, sc, _, _ in CASES}
    seq0 = int(time.time())                                                  # .. with fresh seq numbers
    for i in range(args.count):
        for d, dev in devs.items():
            p = dev.next_payload(start)
            p["seq"] = seq0 + i
            client.publish(f"baby-monitor/{d}/telemetry", json.dumps(p), qos=1)
        time.sleep(args.interval)
    time.sleep(5)
    client.loop_stop()

    failed = 0
    for d, sc, want_sev, want_alert in CASES:
        bid = babies[d]
        latest = api.get(f"/babies/{bid}/latest").json()
        sev = latest["analysis"]["severity"] if latest["analysis"] else None
        alerts = api.get(f"/babies/{bid}/alerts", params={"state": "open,acknowledged"}).json()["items"]
        cats = {a["category"] for a in alerts}
        ok = sev == want_sev and (want_alert is None or want_alert in cats) and (want_alert or "health" not in cats)
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {sc:12s} severity={sev} (want {want_sev})  open alerts={sorted(cats)}")
    print("all passed" if not failed else f"{failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
