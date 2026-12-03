"""Layer 4: optional LLM explanation (English + Arabic). Never blocks an alert; never changes severity.

Gets ONLY the structured result. Output is post-checked by guard.check(); on any problem the
template text is kept. Provider/key come from .env (LLM_PROVIDER, ANTHROPIC_API_KEY, LLM_MODEL).
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Optional

from . import guard

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You write short, calm, parent-friendly explanations of baby-monitor readings.
You receive a JSON summary produced by a rule engine. Rules you must follow:
- Explain only what is in the JSON. Do not add facts.
- Do NOT change or reinterpret the severity. Use wording that matches the given severity exactly.
- Do NOT diagnose, name any disease or condition as a conclusion, or guess causes beyond those listed.
- Do NOT mention any medication, medicine, drug, dose or treatment.
- Temperature is measured on the skin, not the core; say so when temperature is involved.
- Keep the approved recommendation texts' meaning; you may rephrase them simply.
- If severity is "critical", end by telling the parent to contact emergency services or their doctor now and not to wait for the app.
- 2-4 sentences per language. Arabic must be Modern Standard Arabic.
Return JSON with keys "en" and "ar"."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {"en": {"type": "string"}, "ar": {"type": "string"}},
    "required": ["en", "ar"],
    "additionalProperties": False,
}


def enabled() -> bool:
    return os.environ.get("LLM_PROVIDER", "none").lower() == "anthropic" and bool(os.environ.get("ANTHROPIC_API_KEY"))


def structured_input(result: Any, baby_age_days: int) -> dict[str, Any]:
    return {
        "severity": result.severity,
        "baby_age_days": baby_age_days,
        "temperature_c_skin": result.temperature_c,
        "heart_rate_bpm": result.heart_rate_bpm,
        "data_quality": result.quality.overall,
        "triggered_rules": result.rule_ids,
        "approved_recommendations_en": [r["en"] for r in result.recommendations],
        "trend": result.trend,
        "ml_concerning_trend": result.ml.flagged,
    }


async def explain(result: Any, baby_age_days: int) -> Optional[dict[str, str]]:
    """Returns {"en","ar"} if the LLM produced acceptable text, else None (caller keeps the template)."""
    if not enabled():
        return None
    try:
        import anthropic
        client = anthropic.AsyncAnthropic(timeout=30.0, max_retries=1)
        resp = await client.beta.messages.create(
            model=os.environ.get("LLM_MODEL", "claude-opus-5-5"),
            max_tokens=2000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": json.dumps(structured_input(result, baby_age_days), ensure_ascii=False)}],
        )
        if resp.stop_reason == "refusal":
            log.info("LLM refused; keeping template")
            return None
        text = next(b.text for b in resp.content if b.type == "text")
        data = json.loads(text)
    except Exception as exc:
        log.warning("LLM explanation failed, keeping template: %s", exc)
        return None
    problems = guard.check(data["en"], result.severity) + guard.check(data["ar"], result.severity)
    if problems:
        log.warning("LLM text rejected by post-check: %s", problems)
        return None
    return {"en": data["en"].strip(), "ar": data["ar"].strip()}
