"""Builds the telemetry payload (contract in docs/mqtt_schema.json)."""
import time

FW_VERSION = "0.1.0"


def iso_utc(epoch_s=None):
    t = time.gmtime(epoch_s if epoch_s is not None else time.time())
    return "%04d-%02d-%02dT%02d:%02d:%02dZ" % t[:6]


def build(device_id, seq, temp_c, temp_ok, bpm, quality, hr_ok, epoch_s=None):
    return {
        "device_id": device_id,
        "seq": seq,
        "ts": iso_utc(epoch_s),
        "temperature_c": temp_c if temp_c is not None else None,
        "heart_rate_bpm": bpm,
        "hr_signal_quality": round(float(quality), 2),
        "temp_sensor_ok": bool(temp_ok),
        "hr_sensor_ok": bool(hr_ok),
        "fw_version": FW_VERSION,
    }
