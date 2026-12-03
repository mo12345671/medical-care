from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Literal, Optional

Status = Literal["valid", "questionable", "invalid"]
Severity = Literal["normal", "warning", "critical"]
SEVERITY_ORDER: dict[str, int] = {"normal": 0, "warning": 1, "critical": 2}


@dataclass(frozen=True)
class Sample:
    """One reading as the engine sees it. temp_status/hr_status come from the quality gate."""
    ts: datetime
    temperature_c: Optional[float]
    heart_rate_bpm: Optional[int]
    hr_signal_quality: float = 1.0
    temp_sensor_ok: bool = True
    hr_sensor_ok: bool = True
    temp_status: Status = "valid"
    hr_status: Status = "valid"
    seq: Optional[int] = None

    def value(self, metric: str) -> Optional[float]:
        return self.temperature_c if metric == "temperature_c" else (
            None if self.heart_rate_bpm is None else float(self.heart_rate_bpm))

    def status(self, metric: str) -> Status:
        return self.temp_status if metric == "temperature_c" else self.hr_status


@dataclass(frozen=True)
class BabyContext:
    baby_id: int
    age_days: int
    gestational_age_weeks: float
    name: str = "Baby"


@dataclass
class QualityResult:
    overall: Status
    temp_status: Status
    hr_status: Status
    issues: list[str] = field(default_factory=list)


@dataclass
class RuleHit:
    rule_id: str
    severity: Severity
    metric: str
    value: float
    threshold: float
    recommendation_key: str
    duration_s: float = 0.0
    capped: bool = False          # critical lowered to warning because of signal quality


@dataclass
class RulesResult:
    severity: Severity
    hits: list[RuleHit]
    group_id: str
    notes: list[str] = field(default_factory=list)


@dataclass
class MLResult:
    available: bool
    score: Optional[float] = None
    flagged: bool = False
    note: Optional[str] = None
    error: Optional[str] = None


@dataclass
class AnalysisResult:
    quality: QualityResult
    severity: Severity
    rules: RulesResult
    ml: MLResult
    ml_raised: bool
    trend: dict[str, Any]
    recommendations: list[dict[str, str]]
    explanation_en: str
    explanation_ar: str
    sensor_message: Optional[dict[str, str]]
    thresholds_reviewed: bool
    temperature_c: Optional[float]
    heart_rate_bpm: Optional[int]

    @property
    def rule_ids(self) -> list[str]:
        return [h.rule_id for h in self.rules.hits]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["rule_ids"] = self.rule_ids
        return d
