"""Paho MQTT client on its own network thread; hands messages to the asyncio loop without blocking FastAPI."""
from __future__ import annotations

import asyncio
import json
import logging
import ssl
from typing import Any

import paho.mqtt.client as mqtt

from .config import Settings
from .services.ingest import IngestService

log = logging.getLogger(__name__)
SUBSCRIPTIONS = [("baby-monitor/+/telemetry", 1), ("baby-monitor/+/status", 1)]


class MQTTBridge:
    def __init__(self, s: Settings, ingest: IngestService, loop: asyncio.AbstractEventLoop):
        self.s, self.ingest, self.loop = s, ingest, loop
        self.connected = False
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="neonatal-backend", clean_session=False)
        self.client.username_pw_set(s.hivemq_username, s.hivemq_password)
        if s.mqtt_tls:
            self.client.tls_set(tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self.client.reconnect_delay_set(min_delay=1, max_delay=60)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    def start(self) -> None:
        if not self.s.hivemq_host:
            log.warning("HIVEMQ_HOST not set; MQTT disabled")
            return
        self.client.connect_async(self.s.hivemq_host, self.s.hivemq_port, keepalive=30)
        self.client.loop_start()

    def stop(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()

    def _on_connect(self, c: mqtt.Client, _u: Any, _f: Any, rc: Any, _p: Any = None) -> None:
        self.connected = not rc.is_failure if hasattr(rc, "is_failure") else rc == 0
        log.info("MQTT connected: %s", rc)
        if self.connected:
            c.subscribe(SUBSCRIPTIONS)

    def _on_disconnect(self, _c: Any, _u: Any, _f: Any, rc: Any, _p: Any = None) -> None:
        self.connected = False
        log.warning("MQTT disconnected: %s (paho reconnects with backoff)", rc)

    def _on_message(self, _c: Any, _u: Any, msg: mqtt.MQTTMessage) -> None:
        asyncio.run_coroutine_threadsafe(self.ingest.handle(msg.topic, msg.payload), self.loop)

    def publish_command(self, device_id: str, command: dict[str, Any]) -> bool:
        if not self.connected:
            return False
        info = self.client.publish(f"baby-monitor/{device_id}/commands", json.dumps(command), qos=1)
        return info.rc == mqtt.MQTT_ERR_SUCCESS

    def publish_alert(self, device_id: str, alert: dict[str, Any]) -> None:
        if self.connected:
            self.client.publish(f"baby-monitor/{device_id}/alerts", json.dumps(alert, default=str), qos=1)
