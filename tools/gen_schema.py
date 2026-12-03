"""Regenerate docs/mqtt_schema.json from the Pydantic models (single source of truth)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.schemas.telemetry import DeviceStatus, Telemetry  # noqa: E402

schema = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Neonatal monitor MQTT contract",
    "topics": {
        "baby-monitor/{device_id}/telemetry": "device -> backend, QoS 1, payload = Telemetry",
        "baby-monitor/{device_id}/status": "device -> backend, retained, 'online' | 'offline' (Last Will) or DeviceStatus JSON",
        "baby-monitor/{device_id}/alerts": "backend -> listeners",
        "baby-monitor/{device_id}/commands": 'backend -> device, e.g. {"cmd": "set_interval", "seconds": 5} or {"cmd": "reboot"}',
    },
    "definitions": {"Telemetry": Telemetry.model_json_schema(), "DeviceStatus": DeviceStatus.model_json_schema()},
}
out = ROOT / "docs" / "mqtt_schema.json"
out.write_text(json.dumps(schema, indent=2))
print("wrote", out)
