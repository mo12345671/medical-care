"""Desktop tests for the firmware's pure-Python logic (beat detection, temperature validation, buffer)."""
import math
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pico"))

from net.backoff import Backoff  # noqa: E402
from net.buffer import Outbox  # noqa: E402
from sensors.max30205 import raw_to_celsius, validate  # noqa: E402
from sensors.ecg import ECGBeatDetector  # noqa: E402
import telemetry  # noqa: E402

FS = 250
UV_TO_ADC = 21.8   # AD8232 gain ~1100: 1 mV -> ~1.1 V -> ~21800 counts on read_u16 (3.3 V full scale)


def ecg(bpm, seconds=20, r_mv=1.0, noise_mv=0.02, mains_mv=0.05, wander_mv=0.3, jitter=0.02, seed=1):
    """Synthetic newborn-like ECG: P, narrow QRS, T as gaussians; plus baseline wander, 50 Hz hum and noise."""
    rng = random.Random(seed)
    waves = [(-0.18, 0.012, 0.10), (-0.02, 0.006, -0.10), (0.0, 0.006, 1.0), (0.02, 0.007, -0.25), (0.18, 0.030, 0.30)]
    out, t_beat, period = [], 0.5, 60.0 / bpm
    for i in range(int(seconds * FS)):
        t = i / FS
        if t - t_beat >= period:
            t_beat += period
            period = 60.0 / bpm * (1 + rng.gauss(0, jitter))
        dt = t - t_beat
        if dt > period / 2:
            dt -= period
        mv = sum(a * r_mv * math.exp(-((dt - c) / w) ** 2) for c, w, a in waves)
        mv += wander_mv * math.sin(2 * math.pi * 0.3 * t) + mains_mv * math.sin(2 * math.pi * 50 * t) + rng.gauss(0, noise_mv)
        out.append(int(32768 + mv * 1000 * UV_TO_ADC))
    return out


def run(samples, leads_off_from=None):
    d = ECGBeatDetector(FS)
    for i, s in enumerate(samples):
        d.update(s, i * 4, leads_off=leads_off_from is not None and i >= leads_off_from)
    return d


@pytest.mark.parametrize("bpm", [60, 100, 130, 160, 190, 220, 250])
def test_bpm_accuracy_across_neonatal_range(bpm):
    d = run(ecg(bpm))
    assert d.bpm() is not None, d.quality()
    assert abs(d.bpm() - bpm) <= 3, (bpm, d.bpm())
    assert d.quality() >= 0.6


def test_strong_mains_hum_still_detected():
    d = run(ecg(150, mains_mv=0.3))
    assert d.bpm() is not None and abs(d.bpm() - 150) <= 3


def test_leads_off_reports_none_and_zero_quality():
    d = run(ecg(140), leads_off_from=2000)
    assert d.leads_off and d.bpm() is None and d.quality() == 0.0


def test_flat_signal_reports_none():
    d = run([32768 + random.Random(0).randint(-20, 20) for _ in range(5000)])
    assert d.bpm() is None and d.quality() < 0.3


def test_pure_noise_reports_none():
    rng = random.Random(3)
    d = run([32768 + int(rng.gauss(0, 3000)) for _ in range(5000)])
    assert d.bpm() is None


def test_noisy_ecg_lower_quality_than_clean():
    assert run(ecg(140, noise_mv=0.25, seed=4)).quality() < run(ecg(140)).quality()


def test_irregular_rhythm_lower_quality():
    assert run(ecg(140, jitter=0.25, seed=5)).quality() < run(ecg(140, jitter=0.01)).quality()


def test_signal_lost_midway_goes_to_none():
    s = ecg(140, seconds=10) + [32768] * 2500
    assert run(s).bpm() is None


@pytest.mark.parametrize("msb,lsb,expected", [(0x25, 0x00, 37.0), (0x24, 0x80, 36.5), (0xFF, 0x00, -1.0)])
def test_max30205_conversion(msb, lsb, expected):
    assert raw_to_celsius(msb, lsb) == pytest.approx(expected)


@pytest.mark.parametrize("t,ok", [(36.4, True), (24.0, False), (50.0, False), (None, False)])
def test_temperature_validation(t, ok):
    assert validate(t)[1] is ok


def test_outbox_keeps_newest_and_order():
    o = Outbox(3)
    for i in range(5):
        o.push(i)
    assert o.items == [2, 3, 4] and o.dropped == 2
    sent = []
    assert o.flush(lambda p: (sent.append(p) or p != 3)) == 1   # fails at 3, stops, keeps order
    assert o.items == [3, 4]


def test_backoff_grows_and_caps():
    b = Backoff(1, 8)
    times = []
    t = 0
    for _ in range(6):
        b.failed(t); times.append(b.next_at - t); t = b.next_at
    assert times == [1, 2, 4, 8, 8, 8]


def test_payload_matches_backend_schema():
    backend = Path(__file__).resolve().parents[2] / "backend"
    sys.path.insert(0, str(backend))
    from app.schemas.telemetry import Telemetry
    p = telemetry.build("device01", 7, 36.4, True, None, 0.1, True, epoch_s=1_796_212_205)
    t = Telemetry.model_validate(p)
    assert t.heart_rate_bpm is None and t.ts.year >= 2026
