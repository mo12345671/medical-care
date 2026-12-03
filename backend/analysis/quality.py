"""Layer 1: data quality gate. Decides whether a reading can be trusted before any health judgement."""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence

from .rules.config import ThresholdConfig
from .types import QualityResult, Sample, Status


def _last_usable(history: Sequence[Sample], metric: str) -> Optional[Sample]:
    for s in reversed(history):
        if s.status(metric) != "invalid" and s.value(metric) is not None:
            return s
    return None


def assess(sample: Sample, history: Sequence[Sample], cfg: ThresholdConfig,
           received_at: datetime, gap: int = 0) -> QualityResult:
    q = cfg.quality
    issues: list[str] = []

    # temperature
    temp: Status = "valid"
    t = sample.temperature_c
    if not sample.temp_sensor_ok:
        temp = "invalid"; issues.append("temp_sensor_fault")
    elif t is None:
        temp = "invalid"; issues.append("temp_missing")
    elif not (q["temp_physical_range"][0] <= t <= q["temp_physical_range"][1]):
        temp = "invalid"; issues.append("temp_physically_impossible")
    else:
        prev = _last_usable(history, "temperature_c")
        if prev is not None:
            dt = (sample.ts - prev.ts).total_seconds()
            if 0 < dt <= q["jump_window_s"] and abs(t - prev.temperature_c) > q["max_temp_jump_c"]:  # type: ignore[operator]
                temp = "invalid"; issues.append("temp_impossible_jump")

    # heart rate
    hr: Status = "valid"
    h = sample.heart_rate_bpm
    if not sample.hr_sensor_ok:
        hr = "invalid"; issues.append("hr_sensor_fault")
    elif h is None:
        hr = "invalid"; issues.append("hr_no_signal")
    elif not (q["hr_physical_range"][0] <= h <= q["hr_physical_range"][1]):
        hr = "invalid"; issues.append("hr_physically_impossible")
    elif sample.hr_signal_quality < q["hr_quality_invalid_below"]:
        hr = "invalid"; issues.append("hr_signal_quality_too_low")
    else:
        if sample.hr_signal_quality < q["hr_quality_questionable_below"]:
            hr = "questionable"; issues.append("hr_signal_quality_low")
        prev = _last_usable(history, "heart_rate_bpm")
        if prev is not None:
            dt = (sample.ts - prev.ts).total_seconds()
            if 0 < dt <= q["jump_window_s"] and abs(h - prev.heart_rate_bpm) > q["max_hr_jump_bpm"]:  # type: ignore[operator]
                hr = "questionable"; issues.append("hr_sudden_jump")

    # timing
    timing_invalid = False
    age_s = (received_at - sample.ts).total_seconds()
    if age_s < -q["future_tolerance_s"]:
        timing_invalid = True; issues.append("timestamp_in_future")
    elif age_s > q["stale_after_s"]:
        issues.append("stale_reading")
    if gap > 0:
        issues.append(f"data_gap_{gap}_messages")

    if timing_invalid or (temp == "invalid" and hr == "invalid"):
        overall: Status = "invalid"
    elif issues:
        overall = "questionable"
    else:
        overall = "valid"
    return QualityResult(overall=overall, temp_status=temp, hr_status=hr, issues=issues)
