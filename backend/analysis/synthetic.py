"""Synthetic telemetry scenarios. Used by the MQTT simulator, the tests and ML training.

Values model a *skin* sensor (MAX30205-style) on a newborn, so normal skin
temperature sits around 36.0-36.8 C, below core temperature.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator, Optional

SCENARIOS = (
    "normal", "fever", "hypothermia", "tachycardia", "bradycardia",
    "drift", "dropout", "noisy", "spike",
)


@dataclass
class SimDevice:
    device_id: str
    scenario: str = "normal"
    interval_s: float = 5.0
    seed: Optional[int] = None
    onset_s: float = 60.0           # abnormal part starts after this many seconds
    fw_version: str = "sim-0.1.0"
    base_temp: float = 36.5
    base_hr: float = 135.0
    seq: int = 0
    t: float = 0.0
    rng: random.Random = field(init=False)

    def __post_init__(self) -> None:
        if self.scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {self.scenario!r}; choose from {SCENARIOS}")
        self.rng = random.Random(self.seed)

    def _abnormal_level(self, ramp_s: float = 90.0) -> float:
        """0 before onset, ramps to 1 over ramp_s."""
        if self.t < self.onset_s:
            return 0.0
        return min(1.0, (self.t - self.onset_s) / ramp_s)

    def is_abnormal_now(self) -> bool:
        if self.scenario in ("normal", "noisy", "dropout"):
            return False
        if self.scenario == "spike":
            return False
        if self.scenario == "drift":
            return self.t - self.onset_s > 600
        return self._abnormal_level() >= 0.5

    def next_payload(self, start: Optional[datetime] = None) -> dict[str, Any]:
        r = self.rng
        temp: Optional[float] = self.base_temp + 0.05 * math.sin(self.t / 300) + r.gauss(0, 0.05)
        hr: Optional[float] = self.base_hr + 6 * math.sin(self.t / 47) + r.gauss(0, 4)
        q = min(1.0, max(0.0, r.gauss(0.85, 0.05)))
        temp_ok = hr_ok = True
        lvl = self._abnormal_level()
        s = self.scenario
        if s == "fever":
            temp += 2.0 * lvl                       # skin -> ~38.5
            hr += 30 * lvl
        elif s == "hypothermia":
            temp -= 2.3 * lvl                       # skin -> ~34.2
            hr -= 15 * lvl
        elif s == "tachycardia":
            hr += 85 * lvl                          # -> ~220
        elif s == "bradycardia":
            hr -= 75 * lvl                          # -> ~60
        elif s == "drift":
            if self.t > self.onset_s:
                temp += min(2.0, (self.t - self.onset_s) / 900.0)  # +1 C per 15 min
        elif s == "dropout":
            phase = int(self.t // 30) % 4
            if phase == 2:
                hr_ok, hr, q = False, None, 0.0
            if phase == 3:
                temp_ok, temp = False, None
        elif s == "noisy":
            q = r.uniform(0.05, 0.4)
            hr = hr + r.gauss(0, 35) if r.random() > 0.3 else None
        elif s == "spike":
            if abs(self.t - self.onset_s) < self.interval_s / 2:
                temp, hr = self.base_temp + 2.5, 230
        start = start or datetime.now(timezone.utc)
        payload = {
            "device_id": self.device_id,
            "seq": self.seq,
            "ts": (start + timedelta(seconds=self.t)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "temperature_c": None if temp is None else round(temp, 2),
            "heart_rate_bpm": None if hr is None else int(round(hr)),
            "hr_signal_quality": round(q, 2),
            "temp_sensor_ok": temp_ok,
            "hr_sensor_ok": hr_ok,
            "fw_version": self.fw_version,
        }
        self.seq += 1
        self.t += self.interval_s
        return payload

    def stream(self, n: int, start: Optional[datetime] = None) -> Iterator[dict[str, Any]]:
        start = start or datetime(2026, 12, 2, 12, 0, 0, tzinfo=timezone.utc)
        for _ in range(n):
            yield self.next_payload(start)
