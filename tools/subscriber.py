"""Print everything arriving under baby-monitor/#. Use it to check the HiveMQ link."""
from __future__ import annotations

import time

from mqtt_common import make_client


def main() -> None:
    client = make_client(f"subscriber-{int(time.time())}")

    def on_connect(c, _u, _f, rc, _p=None):  # type: ignore[no-untyped-def]
        print(f"connected rc={rc}; subscribing to baby-monitor/#")
        c.subscribe("baby-monitor/#", qos=1)

    def on_message(_c, _u, msg):  # type: ignore[no-untyped-def]
        print(f"{time.strftime('%H:%M:%S')} {msg.topic} retain={msg.retain} {msg.payload.decode(errors='replace')}")

    client.on_connect = on_connect
    client.on_message = on_message
    client.loop_forever()


if __name__ == "__main__":
    main()
