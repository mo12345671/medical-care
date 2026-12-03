"""Layer 2: rule-based safety engine. Final authority on severity; the only source of 'critical'."""
from __future__ import annotations

from typing import Any, Sequence

from ..types import SEVERITY_ORDER, BabyContext, RuleHit, RulesResult, Sample
from .config import RuleDef, ThresholdConfig


def _cmp(op: str, v: float, thr: float) -> bool:
    return v < thr if op == "lt" else v > thr


def _level(rule: RuleDef, thr: float, samples: Sequence[Sample], max_gap: float) -> RuleHit | None:
    """Condition must hold on the newest usable readings for sustain_readings and sustain_seconds.
    Invalid readings are skipped (a short dropout does not reset an ongoing condition);
    a gap longer than max_gap breaks the streak."""
    m = rule.metric
    streak: list[Sample] = []
    newest_ts = samples[-1].ts
    for s in reversed(samples):
        if s.status(m) == "invalid" or s.value(m) is None:
            continue
        ref = streak[-1].ts if streak else newest_ts
        if (ref - s.ts).total_seconds() > max_gap:
            break
        if not _cmp(rule.op, s.value(m), thr):  # type: ignore[arg-type]
            break
        streak.append(s)
    if len(streak) < rule.sustain_readings:
        return None
    duration = (streak[0].ts - streak[-1].ts).total_seconds()
    if duration < rule.sustain_seconds:
        return None
    n_valid = sum(1 for s in streak if s.status(m) == "valid")
    if n_valid * 2 < len(streak):
        return None  # mostly weak-signal readings: treat as a sensor problem, not a health finding
    severity = rule.severity
    capped = False
    if severity == "critical" and any(s.status(m) == "questionable" for s in streak):
        severity, capped = "warning", True
    return RuleHit(rule.rule_id, severity, m, streak[0].value(m), thr, "", duration, capped)  # type: ignore[arg-type]


def _rate(rule: RuleDef, thr: float, samples: Sequence[Sample]) -> RuleHit | None:
    m = rule.metric
    end = samples[-1].ts
    pts = [(s.ts, s.value(m)) for s in samples
           if s.status(m) == "valid" and s.value(m) is not None
           and (end - s.ts).total_seconds() <= rule.window_seconds]
    if len(pts) < rule.min_readings:
        return None
    span = (pts[-1][0] - pts[0][0]).total_seconds()
    if span < rule.window_seconds * 0.5:
        return None
    change = slope_per_s(pts) * rule.window_seconds
    if not _cmp(rule.op, change, thr):
        return None
    return RuleHit(rule.rule_id, rule.severity, m, round(change, 2), thr, "", span)  # type: ignore[arg-type]


def slope_per_s(pts: Sequence[tuple[Any, float]]) -> float:
    t0 = pts[0][0]
    xs = [(t - t0).total_seconds() for t, _ in pts]
    ys = [v for _, v in pts]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    return 0.0 if den == 0 else sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def evaluate(samples: Sequence[Sample], baby: BabyContext, cfg: ThresholdConfig) -> RulesResult:
    """samples: chronological, last one is the current reading (already quality-tagged)."""
    group, notes = cfg.select_group(baby.age_days, baby.gestational_age_weeks)
    max_gap = float(cfg.quality["max_gap_s"])
    hits: list[RuleHit] = []
    for rid, rule in cfg.rules.items():
        thr = float(group["thresholds"][rid]["value"])
        hit = _level(rule, thr, samples, max_gap) if rule.kind == "level" else _rate(rule, thr, samples)
        if hit:
            hit.recommendation_key = cfg.rule_recommendation[rid]
            hits.append(hit)
    severity = "normal"
    for h in hits:
        if SEVERITY_ORDER[h.severity] > SEVERITY_ORDER[severity]:
            severity = h.severity
    hits.sort(key=lambda h: -SEVERITY_ORDER[h.severity])
    return RulesResult(severity=severity, hits=hits, group_id=group["id"], notes=notes)  # type: ignore[arg-type]
