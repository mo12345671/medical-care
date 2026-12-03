"""Table-driven tests for the quality gate + rule engine across age groups and simulator scenarios."""
from __future__ import annotations

import pytest

from analysis.types import BabyContext

from .conftest import run, scenario, series

TERM_NEWBORN = BabyContext(1, 3, 39.0)
TERM_2WK = BabyContext(2, 14, 40.0)
TERM_6WK = BabyContext(3, 42, 39.0)
PRETERM_1WK = BabyContext(4, 6, 33.0)
PRETERM_6WK = BabyContext(5, 45, 34.0)
ALL_BABIES = [TERM_NEWBORN, TERM_2WK, TERM_6WK, PRETERM_1WK, PRETERM_6WK]


@pytest.mark.parametrize("baby", ALL_BABIES, ids=lambda b: f"age{b.age_days}_ga{b.gestational_age_weeks}")
@pytest.mark.parametrize("name,final_severity,rule_prefix", [
    ("normal", "normal", None),
    ("fever", "critical", "TEMP_HIGH"),
    ("hypothermia", "critical", "TEMP_LOW"),
    ("tachycardia", "critical", "HR_HIGH"),
    ("bradycardia", "critical", "HR_LOW"),
    ("spike", "normal", None),
    ("dropout", "normal", None),
])
def test_scenarios_by_age_group(engine, baby, name, final_severity, rule_prefix):
    results = scenario(engine, name, baby, n=200)
    last = results[-1]
    if name == "dropout":
        # dropouts never produce a health alert at any point
        assert all(r.severity == "normal" for r in results)
        return
    assert last.severity == final_severity, (name, last.rule_ids, last.quality.issues)
    if rule_prefix:
        assert any(r.startswith(rule_prefix) for r in last.rule_ids)
    if name in ("normal", "spike"):
        assert all(r.severity == "normal" for r in results)


@pytest.mark.parametrize("baby,expected_group", [
    (TERM_NEWBORN, "term_0_7"), (TERM_2WK, "term_8_28"), (TERM_6WK, "term_29_90"),
    (PRETERM_1WK, "preterm_0_28"), (PRETERM_6WK, "preterm_29_90"),
])
def test_age_group_selection(cfg, baby, expected_group):
    g, notes = cfg.select_group(baby.age_days, baby.gestational_age_weeks)
    assert g["id"] == expected_group and notes == []


def test_age_beyond_groups_falls_back_with_note(cfg):
    g, notes = cfg.select_group(400, 39.0)
    assert g["id"] == "term_29_90" and notes


def test_preterm_threshold_is_stricter_than_term(engine):
    # skin 35.7 C sustained: preterm warns (< 35.8), term does not (< 35.5)
    s = series([35.7] * 12, [140] * 12)
    assert run(engine, s, PRETERM_1WK)[-1].severity == "warning"
    assert run(engine, s, TERM_NEWBORN)[-1].severity == "normal"


def test_single_spike_does_not_alert(engine):
    temps = [36.5] * 10 + [38.6] + [36.5] * 10
    hrs = [140] * 10 + [230] + [140] * 10
    assert all(r.severity == "normal" for r in run(engine, series(temps, hrs), TERM_NEWBORN))


def test_sustained_abnormal_alerts_and_needs_duration(engine):
    # a 2 C step is held back for 30 s by the impossible-jump check, then must persist for 20 s
    res = run(engine, series([36.5] * 5 + [38.5] * 20, [140] * 25), TERM_NEWBORN)
    assert res[6].severity == "normal"
    assert res[12].severity == "normal"
    assert res[-1].severity == "critical"
    assert "TEMP_HIGH_CRIT" in res[-1].rule_ids


def test_sensor_error_vs_real_abnormal(engine):
    """Flagged sensor faults and impossible values must never become health alerts."""
    from analysis.types import Sample
    from .conftest import T0
    from datetime import timedelta
    faults = [Sample(T0 + timedelta(seconds=5 * i), 85.0, 390, 0.9) for i in range(10)]        # impossible
    faults += [Sample(T0 + timedelta(seconds=50 + 5 * i), None, None, 0.0, False, False) for i in range(10)]
    res = run(engine, faults, TERM_NEWBORN)
    assert all(r.severity == "normal" and r.quality.overall == "invalid" for r in res)
    assert res[-1].sensor_message and "sensor" in res[-1].sensor_message["en"].lower()
    real = run(engine, series([36.5 + 0.1 * i for i in range(21)] + [38.5] * 10, [140] * 31), TERM_NEWBORN)
    assert real[-1].severity == "critical" and real[-1].quality.overall == "valid"


def test_impossible_temperature_jump_is_invalid(engine):
    res = run(engine, series([36.5, 36.5, 39.0, 39.0], [140] * 4), TERM_NEWBORN)
    assert "temp_impossible_jump" in res[2].quality.issues


def test_low_signal_quality_hr_is_ignored(engine):
    res = run(engine, series([36.5] * 12, [60] * 12, quality=0.1), TERM_NEWBORN)
    assert all(r.severity == "normal" for r in res)
    assert "hr_signal_quality_too_low" in res[-1].quality.issues


def test_questionable_signal_caps_critical_to_warning(engine):
    # quality 0.5 -> questionable, HR 60 is below the critical line but cannot be critical on a weak signal
    from analysis.types import Sample
    from .conftest import T0
    from datetime import timedelta
    s = [Sample(T0 + timedelta(seconds=5 * i), 36.5, 60, 0.85 if i % 2 else 0.5) for i in range(12)]
    last = run(engine, s, TERM_NEWBORN)[-1]
    assert last.severity == "warning"
    assert any(h.capped for h in last.rules.hits)


def test_slow_drift_triggers_rate_or_level_rule(engine):
    temps = [36.4 + 0.01 * i for i in range(200)]   # +1.0 C over ~16 min
    res = run(engine, series(temps, [140] * 200), TERM_NEWBORN)
    ids = {rid for r in res for rid in r.rule_ids}
    assert ids & {"TEMP_RISE_FAST", "TEMP_HIGH_WARN"}


def test_missing_data_gap_breaks_sustained_streak(engine):
    from .conftest import T0
    from datetime import timedelta
    a = series([38.5] * 2, [140] * 2)
    b = series([38.5] * 2, [140] * 2, start=T0 + timedelta(minutes=10))   # 10 min gap > max_gap_s
    res = run(engine, a + b, TERM_NEWBORN)
    assert res[-1].severity == "normal"


def test_stale_and_gap_mark_questionable(engine, cfg):
    from analysis.quality import assess
    from datetime import timedelta
    s = series([36.5], [140])[0]
    q = assess(s, [], cfg, s.ts + timedelta(minutes=10), gap=3)
    assert q.overall == "questionable" and "stale_reading" in q.issues and "data_gap_3_messages" in q.issues
    q2 = assess(s, [], cfg, s.ts - timedelta(minutes=5))
    assert q2.overall == "invalid" and "timestamp_in_future" in q2.issues


def test_every_threshold_has_source_and_unreviewed_flag(cfg):
    for g in cfg.groups:
        for rid, t in g["thresholds"].items():
            assert t["source"], (g["id"], rid)
            assert t["clinically_reviewed"] is False
    assert cfg.all_reviewed is False


def test_skin_temperature_note_in_temperature_explanations(engine):
    last = run(engine, series([38.5] * 10, [140] * 10), TERM_NEWBORN)[-1]
    assert "skin" in last.explanation_en.lower()
    assert "الجلد" in last.explanation_ar


def test_critical_text_has_emergency_line(engine):
    last = run(engine, series([38.5] * 10, [140] * 10), TERM_NEWBORN)[-1]
    assert "emergency services or your doctor now" in last.explanation_en
