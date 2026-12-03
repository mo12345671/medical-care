"""Layer 3: ML anomaly model wrapper. Can only flag; never sets severity on its own."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional, Sequence

import joblib
import numpy as np

from ..types import BabyContext, MLResult, Sample
from .features import FEATURE_NAMES, extract

log = logging.getLogger(__name__)

MIN_HISTORY = 12      # usable readings needed before the model says anything
VOTE_WINDOW = 5       # score the last 5 readings ...
VOTE_NEEDED = 3       # ... and flag only if at least 3 are anomalous (no single-spike flags)


class AnomalyModel:
    def __init__(self, bundle: dict[str, Any]):
        if bundle.get("features") != FEATURE_NAMES:
            raise ValueError("model feature list does not match runtime features; retrain")
        self.pipeline = bundle["pipeline"]
        self.threshold: float = float(bundle["threshold"])
        self.z_threshold: float = float(bundle.get("z_threshold", 3.5))
        self.version: str = bundle.get("version", "unknown")

    @classmethod
    def load(cls, path: str | Path) -> Optional["AnomalyModel"]:
        try:
            return cls(joblib.load(path))
        except Exception as exc:  # missing file, wrong sklearn version, bad bundle
            log.warning("ML model unavailable (%s): %s. Falling back to rules only.", path, exc)
            return None

    def raw_scores(self, X: np.ndarray) -> np.ndarray:
        return -self.pipeline.score_samples(X)  # higher = more anomalous

    def point_flags(self, X: np.ndarray) -> np.ndarray:
        if_flag = self.raw_scores(X) > self.threshold
        zi = [FEATURE_NAMES.index("temp_z"), FEATURE_NAMES.index("hr_z")]
        z_flag = (np.abs(X[:, zi]) > self.z_threshold).any(axis=1)
        return if_flag | z_flag

    def assess(self, samples: Sequence[Sample], baby: BabyContext) -> MLResult:
        usable = [s for s in samples if s.temp_status != "invalid" or s.hr_status != "invalid"]
        if len(usable) < MIN_HISTORY:
            return MLResult(available=True, note="not enough history yet")
        n = len(samples)
        X = np.vstack([extract(samples[: n - k], baby) for k in range(min(VOTE_WINDOW, n - 1) - 1, -1, -1)])
        flags = self.point_flags(X)
        score = float(1 / (1 + np.exp(-(self.raw_scores(X[-1:])[0] - self.threshold) * 10)))
        flagged = int(flags.sum()) >= VOTE_NEEDED
        return MLResult(available=True, score=round(score, 3), flagged=flagged,
                        note="concerning trend compared with this baby's usual pattern" if flagged else None)
