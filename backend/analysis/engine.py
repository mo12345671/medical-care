"""Hybrid analysis engine: quality gate -> rules (authority) -> ML (raise-only) -> template explanation."""
from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime
from typing import Optional, Sequence

from .explain import templates
from .ml.model import AnomalyModel
from .quality import assess
from .rules.config import ThresholdConfig, load_config
from .rules.engine import evaluate, slope_per_s
from .types import AnalysisResult, BabyContext, MLResult, RulesResult, Sample

log = logging.getLogger(__name__)


class AnalysisEngine:
    def __init__(self, cfg: Optional[ThresholdConfig] = None, model: Optional[AnomalyModel] = None):
        self.cfg = cfg or load_config()
        self.model = model
        if model is None:
            log.warning("Analysis engine running in rules-only mode (no ML model).")

    def tag(self, sample: Sample, history: Sequence[Sample], received_at: datetime, gap: int = 0):
        """Run the quality gate and return (tagged_sample, quality)."""
        q = assess(sample, history, self.cfg, received_at, gap)
        return replace(sample, temp_status=q.temp_status, hr_status=q.hr_status), q

    def analyze(self, sample: Sample, history: Sequence[Sample], baby: BabyContext,
                received_at: datetime, gap: int = 0) -> AnalysisResult:
        tagged, quality = self.tag(sample, history, received_at, gap)
        samples = [*history, tagged]
        trend = self._trend(samples)
        reviewed = self.cfg.all_reviewed

        if quality.overall == "invalid":
            # No health judgement on untrustworthy data.
            rules = RulesResult(severity="normal", hits=[], group_id="n/a", notes=["skipped: invalid reading"])
            msg = templates.sensor_message(self.cfg)
            return AnalysisResult(quality, "normal", rules, MLResult(available=self.model is not None, note="skipped"),
                                  False, trend, [msg], msg["en"], msg["ar"], msg, reviewed,
                                  tagged.temperature_c, tagged.heart_rate_bpm)

        rules = evaluate(samples, baby, self.cfg)
        severity = rules.severity

        ml = MLResult(available=False, note="model not loaded; rules only")
        if self.model is not None:
            try:
                ml = self.model.assess(samples, baby)
            except Exception as exc:
                log.exception("ML scoring failed; rules only")
                ml = MLResult(available=False, error=str(exc))

        ml_raised = False
        if ml.flagged and severity == "normal" and quality.overall == "valid":
            severity, ml_raised = "warning", True   # raise by one level, never to critical, never lower

        keys = []
        for h in rules.hits:
            if h.recommendation_key not in keys:
                keys.append(h.recommendation_key)
        if ml_raised:
            keys.append("ML_TREND")
        recs = [dict(self.cfg.recommendations[k]) for k in keys]
        if severity == "critical":
            recs.append(dict(self.cfg.recommendations["CRITICAL_SUFFIX"]))
        en, ar = templates.build(severity, rules.hits, ml.flagged, self.cfg)
        sensor_msg = templates.sensor_message(self.cfg) if quality.overall == "questionable" and (
            quality.temp_status == "invalid" or quality.hr_status == "invalid") else None
        return AnalysisResult(quality, severity, rules, ml, ml_raised, trend, recs, en, ar, sensor_msg,
                              reviewed, tagged.temperature_c, tagged.heart_rate_bpm)

    @staticmethod
    def _trend(samples: Sequence[Sample]) -> dict[str, Optional[float]]:
        out: dict[str, Optional[float]] = {}
        end = samples[-1].ts
        for metric, key in (("temperature_c", "temp_change_10min"), ("heart_rate_bpm", "hr_change_10min")):
            pts = [(s.ts, s.value(metric)) for s in samples
                   if s.status(metric) == "valid" and s.value(metric) is not None and (end - s.ts).total_seconds() <= 600]
            out[key] = round(slope_per_s(pts) * 600, 2) if len(pts) >= 3 else None  # type: ignore[arg-type]
        return out
