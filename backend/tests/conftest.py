from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from analysis.engine import AnalysisEngine  # noqa: E402
from analysis.rules.config import load_config  # noqa: E402
from analysis.synthetic import SimDevice  # noqa: E402
from analysis.types import BabyContext, Sample  # noqa: E402

T0 = datetime(2026, 12, 2, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def cfg():
    return load_config()


@pytest.fixture
def engine(cfg):
    return AnalysisEngine(cfg=cfg, model=None)


def series(temps, hrs, step_s: float = 5.0, quality: float = 0.85, start=T0):
    """Build raw samples from parallel lists (None allowed)."""
    return [Sample(start + timedelta(seconds=i * step_s), t, h, quality) for i, (t, h) in enumerate(zip(temps, hrs))]


def run(engine, samples, baby):
    """Feed samples one by one like the backend does; return list of results."""
    hist, out = [], []
    for s in samples:
        r = engine.analyze(s, hist, baby, s.ts)
        out.append(r)
        hist.append(engine.tag(s, hist, s.ts)[0])
    return out


def scenario(engine, name: str, baby: BabyContext, n: int = 300, seed: int = 7, onset: float = 60.0):
    d = SimDevice("t", name, seed=seed, onset_s=onset)
    samples = []
    for p in d.stream(n, T0):
        ts = datetime.fromisoformat(p["ts"].replace("Z", "+00:00"))
        samples.append(Sample(ts, p["temperature_c"], p["heart_rate_bpm"], p["hr_signal_quality"],
                              p["temp_sensor_ok"], p["hr_sensor_ok"]))
    return run(engine, samples, baby)
