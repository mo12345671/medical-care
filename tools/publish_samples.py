"""Publish every file in tools/sample_messages/ once (including the malformed ones)."""
from __future__ import annotations

import time
from pathlib import Path

from mqtt_common import make_client

SAMPLES = Path(__file__).parent / "sample_messages"


def main() -> None:
    client = make_client(f"samples-{int(time.time())}")
    client.loop_start()
    time.sleep(2)
    for f in sorted(SAMPLES.glob("*.json")):
        client.publish("baby-monitor/device01/telemetry", f.read_bytes(), qos=1).wait_for_publish(5)
        print("sent", f.name)
    client.loop_stop()


if __name__ == "__main__":
    main()
