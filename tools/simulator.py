"""Publish simulated telemetry for one or more fake devices to HiveMQ.

Examples:
  python tools/simulator.py                                  # device01 normal
  python tools/simulator.py --device device02:fever --device device03:bradycardia
  python tools/simulator.py --all --interval 2               # one device per scenario
"""
from __future__ import annotations

import argparse
import json
import threading
import time
from datetime import datetime, timezone

from mqtt_common import make_client

from analysis.synthetic import SCENARIOS, SimDevice


def run_device(dev: SimDevice, count: int | None, stop: threading.Event) -> None:
    base = f"baby-monitor/{dev.device_id}"
    client = make_client(f"sim-{dev.device_id}", will_topic=f"{base}/status")

    def on_connect(c, _u, _f, rc, _p=None):  # type: ignore[no-untyped-def]
        print(f"[{dev.device_id}] connected rc={rc}")
        c.publish(f"{base}/status", "online", qos=1, retain=True)
        c.subscribe(f"{base}/commands", qos=1)

    def on_message(_c, _u, msg):  # type: ignore[no-untyped-def]
        print(f"[{dev.device_id}] command: {msg.payload.decode(errors='replace')}")
        try:
            cmd = json.loads(msg.payload)
            if cmd.get("cmd") == "set_interval":
                dev.interval_s = float(cmd["seconds"])
        except (ValueError, KeyError):
            pass

    client.on_connect = on_connect
    client.on_message = on_message
    client.loop_start()
    start = datetime.now(timezone.utc)
    sent = 0
    try:
        while not stop.is_set() and (count is None or sent < count):
            # wall-clock timestamps: ts = start + simulated seconds
            payload = dev.next_payload(start)
            info = client.publish(f"{base}/telemetry", json.dumps(payload), qos=1)
            print(f"[{dev.device_id}] seq={payload['seq']} T={payload['temperature_c']} "
                  f"HR={payload['heart_rate_bpm']} q={payload['hr_signal_quality']} mid={info.mid}")
            sent += 1
            stop.wait(dev.interval_s)
    finally:
        client.publish(f"{base}/status", "offline", qos=1, retain=True).wait_for_publish(5)
        client.loop_stop()
        client.disconnect()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", action="append", default=[], help="device_id:scenario")
    ap.add_argument("--all", action="store_true", help="one device per scenario (device01..)")
    ap.add_argument("--interval", type=float, default=5.0)
    ap.add_argument("--onset", type=float, default=60.0, help="seconds before the abnormal part starts")
    ap.add_argument("--count", type=int, default=None, help="messages per device, default forever")
    args = ap.parse_args()

    specs = [s.split(":", 1) for s in args.device]
    if args.all:
        specs = [[f"device{i + 1:02d}", sc] for i, sc in enumerate(SCENARIOS)]
    if not specs:
        specs = [["device01", "normal"]]
    stop = threading.Event()
    threads = []
    for dev_id, *rest in specs:
        dev = SimDevice(dev_id, scenario=rest[0] if rest else "normal",
                        interval_s=args.interval, onset_s=args.onset)
        dev.seq = int(time.time())     # fresh seq numbers on every run, like the Pico after a reboot
        # simulated time advances with wall clock, so the ts stays realistic
        t = threading.Thread(target=run_device, args=(dev, args.count, stop), daemon=True)
        t.start()
        threads.append(t)
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(0.5)
    except KeyboardInterrupt:
        stop.set()
        for t in threads:
            t.join(timeout=6)


if __name__ == "__main__":
    main()
