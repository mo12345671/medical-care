"""Shared MQTT connection helpers for the simulator and subscriber. Reads ../.env."""
from __future__ import annotations

import os
import ssl
import sys
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / ".env")


def make_client(client_id: str, will_topic: str | None = None) -> mqtt.Client:
    host = os.environ.get("HIVEMQ_HOST", "")
    if not host or "your-cluster" in host:
        sys.exit("HIVEMQ_HOST is not set. Copy .env.example to .env and fill it in.")
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, clean_session=True)
    client.username_pw_set(os.environ.get("HIVEMQ_USERNAME"), os.environ.get("HIVEMQ_PASSWORD"))
    if os.environ.get("MQTT_TLS", "true").lower() == "true":
        client.tls_set(tls_version=ssl.PROTOCOL_TLS_CLIENT)
    if will_topic:
        client.will_set(will_topic, "offline", qos=1, retain=True)
    client.reconnect_delay_set(min_delay=1, max_delay=60)
    client.connect_async(host, int(os.environ.get("HIVEMQ_PORT", "8883")), keepalive=30)
    return client
