"""Template explanations for every rule. The system works fully with these alone (no LLM, no internet)."""
from __future__ import annotations

from ..rules.config import ThresholdConfig
from ..types import RuleHit

# Per-rule phrasing. {v}=measured value, {t}=threshold, {d}=duration in seconds.
RULE_TEXT: dict[str, dict[str, str]] = {
    "TEMP_LOW_WARN":  {"en": "Skin temperature {v:.1f} °C has stayed below {t:.1f} °C for about {d:.0f} seconds.",
                       "ar": "درجة حرارة الجلد {v:.1f} °م بقيت أقل من {t:.1f} °م لمدة {d:.0f} ثانية تقريباً."},
    "TEMP_LOW_CRIT":  {"en": "Skin temperature {v:.1f} °C has stayed well below the expected range (under {t:.1f} °C) for about {d:.0f} seconds.",
                       "ar": "درجة حرارة الجلد {v:.1f} °م بقيت أقل بكثير من المعدل المتوقع (أقل من {t:.1f} °م) لمدة {d:.0f} ثانية تقريباً."},
    "TEMP_HIGH_WARN": {"en": "Skin temperature {v:.1f} °C has stayed above {t:.1f} °C for about {d:.0f} seconds.",
                       "ar": "درجة حرارة الجلد {v:.1f} °م بقيت أعلى من {t:.1f} °م لمدة {d:.0f} ثانية تقريباً."},
    "TEMP_HIGH_CRIT": {"en": "Skin temperature {v:.1f} °C has stayed well above the expected range (over {t:.1f} °C) for about {d:.0f} seconds.",
                       "ar": "درجة حرارة الجلد {v:.1f} °م بقيت أعلى بكثير من المعدل المتوقع (أكثر من {t:.1f} °م) لمدة {d:.0f} ثانية تقريباً."},
    "HR_LOW_WARN":    {"en": "Heart rate {v:.0f} bpm has stayed below {t:.0f} bpm for about {d:.0f} seconds.",
                       "ar": "نبض القلب {v:.0f} نبضة/دقيقة بقي أقل من {t:.0f} لمدة {d:.0f} ثانية تقريباً."},
    "HR_LOW_CRIT":    {"en": "Heart rate {v:.0f} bpm has stayed well below the expected range (under {t:.0f} bpm) for about {d:.0f} seconds.",
                       "ar": "نبض القلب {v:.0f} نبضة/دقيقة بقي أقل بكثير من المعدل المتوقع (أقل من {t:.0f}) لمدة {d:.0f} ثانية تقريباً."},
    "HR_HIGH_WARN":   {"en": "Heart rate {v:.0f} bpm has stayed above {t:.0f} bpm for about {d:.0f} seconds.",
                       "ar": "نبض القلب {v:.0f} نبضة/دقيقة بقي أعلى من {t:.0f} لمدة {d:.0f} ثانية تقريباً."},
    "HR_HIGH_CRIT":   {"en": "Heart rate {v:.0f} bpm has stayed well above the expected range (over {t:.0f} bpm) for about {d:.0f} seconds.",
                       "ar": "نبض القلب {v:.0f} نبضة/دقيقة بقي أعلى بكثير من المعدل المتوقع (أكثر من {t:.0f}) لمدة {d:.0f} ثانية تقريباً."},
    "TEMP_RISE_FAST": {"en": "Skin temperature has risen by about {v:.1f} °C in the last 10 minutes.",
                       "ar": "ارتفعت درجة حرارة الجلد بحوالي {v:.1f} °م خلال آخر 10 دقائق."},
    "TEMP_FALL_FAST": {"en": "Skin temperature has dropped by about {va:.1f} °C in the last 10 minutes.",
                       "ar": "انخفضت درجة حرارة الجلد بحوالي {va:.1f} °م خلال آخر 10 دقائق."},
}

SEVERITY_HEADER = {
    "normal":   {"en": "Readings are within the expected range.", "ar": "القراءات ضمن المعدل المتوقع."},
    "warning":  {"en": "Attention needed.", "ar": "يحتاج إلى انتباه."},
    "critical": {"en": "Urgent: check your baby now.", "ar": "عاجل: افحص طفلك الآن."},
}
ML_NOTE = {"en": "The pattern also looks different from your baby's usual readings.",
           "ar": "النمط أيضاً يبدو مختلفاً عن القراءات المعتادة لطفلك."}
CAPPED_NOTE = {"en": "The heart-rate signal was weak, so this is shown as a warning until a clearer reading confirms it.",
               "ar": "إشارة النبض كانت ضعيفة، لذلك يظهر كتحذير حتى تؤكده قراءة أوضح."}
SKIN_NOTE_AR = "الحرارة تُقاس على الجلد وليس داخل الجسم، وعادة تكون أقل من قياس الإبط أو الشرج وتتأثر بالملابس وحرارة الغرفة وتثبيت الحساس."


def build(severity: str, hits: list[RuleHit], ml_flag: bool, cfg: ThresholdConfig) -> tuple[str, str]:
    en: list[str] = [SEVERITY_HEADER[severity]["en"]]
    ar: list[str] = [SEVERITY_HEADER[severity]["ar"]]
    for h in hits:
        t = RULE_TEXT[h.rule_id]
        kw = {"v": h.value, "va": abs(h.value), "t": h.threshold, "d": h.duration_s}
        en.append(t["en"].format(**kw)); ar.append(t["ar"].format(**kw))
        if h.capped:
            en.append(CAPPED_NOTE["en"]); ar.append(CAPPED_NOTE["ar"])
    if ml_flag:
        en.append(ML_NOTE["en"]); ar.append(ML_NOTE["ar"])
    if any(h.metric == "temperature_c" for h in hits):
        en.append(cfg.skin_note); ar.append(SKIN_NOTE_AR)
    seen: list[str] = []
    for h in hits:
        if h.recommendation_key not in seen:
            seen.append(h.recommendation_key)
    if ml_flag and not hits:
        seen.append("ML_TREND")
    for key in seen:
        en.append(cfg.recommendations[key]["en"]); ar.append(cfg.recommendations[key]["ar"])
    if severity == "critical":
        en.append(cfg.recommendations["CRITICAL_SUFFIX"]["en"]); ar.append(cfg.recommendations["CRITICAL_SUFFIX"]["ar"])
    return " ".join(en), " ".join(ar)


def sensor_message(cfg: ThresholdConfig) -> dict[str, str]:
    return dict(cfg.recommendations["SENSOR"])
