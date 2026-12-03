"""Loads thresholds.yaml and picks the age group. No threshold values live in Python."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

DEFAULT_PATH = Path(__file__).with_name("thresholds.yaml")


@dataclass(frozen=True)
class RuleDef:
    rule_id: str
    metric: str
    kind: str
    op: str
    severity: str
    sustain_readings: int = 1
    sustain_seconds: float = 0.0
    window_seconds: float = 0.0
    min_readings: int = 0


class ThresholdConfig:
    def __init__(self, data: dict[str, Any]):
        self.raw = data
        self.quality: dict[str, Any] = data["quality"]
        self.preterm_below_weeks: float = float(data["preterm_below_weeks"])
        self.rules: dict[str, RuleDef] = {
            rid: RuleDef(rule_id=rid, **spec) for rid, spec in data["rules"].items()
        }
        self.groups: list[dict[str, Any]] = data["groups"]
        self.recommendations: dict[str, dict[str, str]] = data["recommendations"]
        self.rule_recommendation: dict[str, str] = data["rule_recommendation"]
        self.skin_note: str = data["skin_temperature_note"].strip()
        self._validate()

    def _validate(self) -> None:
        for g in self.groups:
            missing = set(self.rules) - set(g["thresholds"])
            if missing:
                raise ValueError(f"group {g['id']} missing thresholds {sorted(missing)}")
            for rid, t in g["thresholds"].items():
                if "source" not in t or "clinically_reviewed" not in t:
                    raise ValueError(f"{g['id']}.{rid} needs source and clinically_reviewed")
        for rid in self.rules:
            if rid not in self.rule_recommendation:
                raise ValueError(f"rule {rid} has no recommendation")

    @property
    def all_reviewed(self) -> bool:
        return all(t["clinically_reviewed"] for g in self.groups for t in g["thresholds"].values())

    def select_group(self, age_days: int, gestational_age_weeks: float) -> tuple[dict[str, Any], list[str]]:
        gestation = "preterm" if gestational_age_weeks < self.preterm_below_weeks else "term"
        notes: list[str] = []
        candidates = [g for g in self.groups if g["gestation"] == gestation]
        for g in candidates:
            lo, hi = g["age_days"]
            if lo <= age_days <= hi:
                return g, notes
        oldest = max(candidates, key=lambda g: g["age_days"][1])
        notes.append(f"age {age_days} days is outside the configured groups; using {oldest['id']}")
        return oldest, notes


@lru_cache(maxsize=4)
def load_config(path: str | None = None) -> ThresholdConfig:
    with open(path or DEFAULT_PATH, encoding="utf-8") as f:
        return ThresholdConfig(yaml.safe_load(f))
