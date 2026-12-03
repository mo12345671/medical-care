"""Post-check for LLM text. Rejects medication names/doses, diagnoses and severity words that don't match."""
from __future__ import annotations

import re

MEDICATION_TERMS = [
    "paracetamol", "acetaminophen", "tylenol", "panadol", "calpol", "ibuprofen", "advil", "motrin", "aspirin",
    "antibiotic", "amoxicillin", "penicillin", "ampicillin", "gentamicin", "cefotaxime", "ceftriaxone",
    "antipyretic", "medication", "medicine", "drug", "syrup", "suppository", "dose", "dosage", "tablet",
    "باراسيتامول", "بنادول", "سيتامول", "ايبوبروفين", "إيبوبروفين", "بروفين", "اسبرين", "أسبرين",
    "مضاد حيوي", "مضادات حيوية", "دواء", "أدوية", "جرعة", "شراب", "تحميلة", "لبوس", "خافض حرارة", "خافض للحرارة",
]
DIAGNOSIS_TERMS = [
    "sepsis", "septic", "meningitis", "pneumonia", "infection", "jaundice", "arrhythmia", "hypothyroid",
    "heart disease", "diagnos", "your baby has", "is suffering from",
    "تسمم", "إنتان", "انتان", "التهاب السحايا", "التهاب رئوي", "عدوى", "يرقان", "عدم انتظام", "تشخيص", "طفلك مصاب",
]
DOSE_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:mg|mcg|µg|ml|mL|ملغ|مغ|مل)\b", re.IGNORECASE)
URGENT_WORDS = ["critical", "emergency", "urgent", "عاجل", "طوارئ", "خطير", "حرج", "إسعاف", "اسعاف"]
CALM_WORDS = ["nothing to worry", "no need to worry", "completely normal", "perfectly normal", "all is fine",
              "لا داعي للقلق", "طبيعي تماماً", "طبيعي تماما", "لا يوجد ما يقلق"]


def check(text: str, severity: str) -> list[str]:
    """Return a list of problems; empty list means the text may be shown."""
    low = text.lower()
    problems = [f"medication:{w}" for w in MEDICATION_TERMS if w in low]
    problems += [f"diagnosis:{w}" for w in DIAGNOSIS_TERMS if w in low]
    if DOSE_RE.search(text):
        problems.append("dose_pattern")
    if severity != "critical":
        problems += [f"severity_escalated:{w}" for w in URGENT_WORDS if w in low]
    if severity != "normal":
        problems += [f"severity_downplayed:{w}" for w in CALM_WORDS if w in low]
    return problems
