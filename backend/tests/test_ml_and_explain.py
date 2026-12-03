from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from analysis.engine import AnalysisEngine
from analysis.explain import guard, llm, templates
from analysis.ml.model import AnomalyModel
from analysis.types import BabyContext, MLResult

from .conftest import run, series

BABY = BabyContext(1, 5, 39.0)
MODEL = Path(__file__).resolve().parents[2] / "ml" / "models" / "anomaly_model.joblib"


class FakeModel:
    """Always flags. Used to prove ML can raise but never lower or create critical."""
    version = "fake"

    def assess(self, samples, baby):
        return MLResult(available=True, score=0.99, flagged=True, note="concerning trend")


class BrokenModel:
    def assess(self, samples, baby):
        raise RuntimeError("boom")


def test_missing_model_falls_back_to_rules(tmp_path):
    assert AnomalyModel.load(tmp_path / "nope.joblib") is None
    eng = AnalysisEngine(model=None)
    last = run(eng, series([38.5] * 10, [140] * 10), BABY)[-1]
    assert last.severity == "critical" and not last.ml.available


def test_broken_model_falls_back_to_rules(cfg):
    eng = AnalysisEngine(cfg=cfg, model=BrokenModel())  # type: ignore[arg-type]
    last = run(eng, series([36.5] * 10, [140] * 10), BABY)[-1]
    assert last.severity == "normal" and last.ml.error == "boom"


def test_ml_can_raise_normal_to_warning_only(cfg):
    eng = AnalysisEngine(cfg=cfg, model=FakeModel())  # type: ignore[arg-type]
    normal = run(eng, series([36.5] * 10, [140] * 10), BABY)[-1]
    assert normal.severity == "warning" and normal.ml_raised
    crit = run(eng, series([38.5] * 10, [140] * 10), BABY)[-1]
    assert crit.severity == "critical" and not crit.ml_raised      # never lowered, never changed


def test_ml_does_not_raise_on_questionable_data(cfg):
    eng = AnalysisEngine(cfg=cfg, model=FakeModel())  # type: ignore[arg-type]
    last = run(eng, series([36.5] * 10, [140] * 10, quality=0.5), BABY)[-1]
    assert last.severity == "normal"


@pytest.mark.skipif(not MODEL.exists(), reason="run ml/train.py first")
def test_trained_model_quiet_on_normal_and_flags_drift(cfg):
    m = AnomalyModel.load(MODEL)
    assert m is not None
    eng = AnalysisEngine(cfg=cfg, model=m)
    rng = np.random.default_rng(0)
    normal = run(eng, series(list(36.5 + rng.normal(0, 0.05, 150)), list((140 + rng.normal(0, 4, 150)).astype(int))), BABY)
    assert sum(r.ml.flagged for r in normal) / len(normal) < 0.05
    drift_t = [36.5] * 100 + [36.5 + 0.012 * i for i in range(120)]   # slow drift that stays under 37.5 for a while
    drift = run(eng, series(drift_t, [140] * 220), BABY)
    assert any(r.ml.flagged for r in drift)


def test_template_exists_for_every_rule(cfg):
    assert set(templates.RULE_TEXT) == set(cfg.rules)


@pytest.mark.parametrize("text,severity,ok", [
    ("Your baby's skin temperature is high. Check clothing and room temperature.", "warning", True),
    ("Give paracetamol to bring the fever down.", "warning", False),
    ("Give 2.5 ml of syrup.", "warning", False),
    ("This could be sepsis.", "critical", False),
    ("This is an emergency, go to hospital.", "warning", False),
    ("Nothing to worry about.", "critical", False),
    ("أعط الطفل باراسيتامول", "warning", False),
    ("درجة حرارة الجلد مرتفعة قليلاً.", "warning", True),
])
def test_llm_guard(text, severity, ok):
    assert (guard.check(text, severity) == []) is ok


def test_llm_disabled_without_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert llm.enabled() is False


def test_llm_input_is_structured_only(engine):
    last = run(engine, series([38.5] * 10, [140] * 10), BABY)[-1]
    data = llm.structured_input(last, 5)
    assert set(data) == {"severity", "baby_age_days", "temperature_c_skin", "heart_rate_bpm", "data_quality",
                         "triggered_rules", "approved_recommendations_en", "trend", "ml_concerning_trend"}
