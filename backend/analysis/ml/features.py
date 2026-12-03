"""Feature extraction shared by training (ml/train.py) and runtime. Keep both in sync by using only this."""
from __future__ import annotations

from typing import Sequence

import numpy as np

from ..types import BabyContext, Sample

WINDOWS = (6, 24, 72)          # readings; at 5 s per reading = 30 s, 2 min, 6 min
BASELINE_EXCLUDE = 24          # recent readings left out of the baby's own baseline
BASELINE_MIN = 24
DEFAULT_BASELINE = {"temp": (36.5, 0.25), "hr": (135.0, 12.0)}  # used until the baby has history

FEATURE_NAMES: list[str] = (
    ["temp", "hr", "hr_quality"]
    + [f"{m}_{s}_{w}" for w in WINDOWS for m in ("temp", "hr") for s in ("mean", "std", "slope")]
    + ["temp_dev", "hr_dev", "temp_z", "hr_z", "age_days", "gest_weeks"]
)


def _series(samples: Sequence[Sample], metric: str) -> tuple[np.ndarray, np.ndarray]:
    t, v = [], []
    for s in samples:
        val = s.value(metric)
        if s.status(metric) != "invalid" and val is not None:
            t.append(s.ts.timestamp()); v.append(val)
    return np.asarray(t, dtype=float), np.asarray(v, dtype=float)


def _stats(t: np.ndarray, v: np.ndarray, fallback: float) -> tuple[float, float, float]:
    if len(v) == 0:
        return fallback, 0.0, 0.0
    if len(v) < 3:
        return float(v.mean()), 0.0, 0.0
    slope = float(np.polyfit((t - t[0]) / 60.0, v, 1)[0])  # per minute
    return float(v.mean()), float(v.std()), slope


def _baseline(v: np.ndarray, key: str) -> tuple[float, float]:
    hist = v[:-BASELINE_EXCLUDE] if len(v) > BASELINE_EXCLUDE else v[:0]
    if len(hist) < BASELINE_MIN:
        return DEFAULT_BASELINE[key]
    med = float(np.median(hist))
    mad = float(np.median(np.abs(hist - med))) * 1.4826
    floor = 0.1 if key == "temp" else 5.0
    return med, max(mad, floor)


def extract(samples: Sequence[Sample], baby: BabyContext) -> np.ndarray:
    """samples: chronological history ending with the reading to describe."""
    tt, tv = _series(samples, "temperature_c")
    ht, hv = _series(samples, "heart_rate_bpm")
    tb, tsd = _baseline(tv, "temp")
    hb, hsd = _baseline(hv, "hr")
    cur = samples[-1]
    temp = cur.temperature_c if cur.temp_status != "invalid" and cur.temperature_c is not None else (
        float(tv[-6:].mean()) if len(tv) else tb)
    hr = float(cur.heart_rate_bpm) if cur.hr_status != "invalid" and cur.heart_rate_bpm is not None else (
        float(hv[-6:].mean()) if len(hv) else hb)
    feats: list[float] = [temp, hr, cur.hr_signal_quality]
    means: dict[tuple[str, int], float] = {}
    for w in WINDOWS:
        for key, (t, v, fb) in (("temp", (tt, tv, temp)), ("hr", (ht, hv, hr))):
            m, sd, sl = _stats(t[-w:], v[-w:], fb)
            means[(key, w)] = m
            feats += [m, sd, sl]
    t_mean, h_mean = means[("temp", 24)], means[("hr", 24)]
    feats += [t_mean - tb, h_mean - hb, (t_mean - tb) / tsd, (h_mean - hb) / hsd,
              float(baby.age_days), float(baby.gestational_age_weeks)]
    return np.asarray(feats, dtype=float)
