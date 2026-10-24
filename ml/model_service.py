"""
Runtime loader for triage + department models.

Department prediction strategy:
  1. Strong KEYWORD match overrides ML (predictable for demo & safety-critical cases).
  2. Otherwise, use the ML department classifier.
  3. If neither produces a result, return None.
"""
import os
from typing import Any, Dict, Optional

import pandas as pd

from config import Config

_triage_model = None
_dept_model = None
_loaded = False


# ---- Keyword → Department override ----
# Checked in order. First match wins.
# These are demo-safe, explainable rules — not clinical guidance.
KEYWORD_TO_DEPT = [
    (["chest pain", "chest pressure", "chest tightness",
      "crushing chest", "chest discomfort"], "Cardiology"),
    (["heart", "palpitation"], "Cardiology"),
    (["stroke", "one-sided weakness", "facial droop", "facial drooping",
      "speech difficulty", "slurred speech", "sudden weakness"], "Neurology"),
    (["severe headache", "worst headache", "sudden headache"], "Neurology"),
    (["pregnancy", "pregnant", "vaginal bleeding",
      "menstrual", "obstetric"], "Obstetrics & Gynecology"),
    (["child", "infant", "baby", "toddler", "young child"], "Pediatrics"),
    (["blue lips", "difficult to wake", "not waking",
      "drowsy child", "swallowed"], "Pediatric Emergency"),
    (["vomiting blood", "blood in vomit", "black stool"], "Gastroenterology"),
    (["abdominal pain", "stomach pain", "severe abdominal"], "Gastroenterology"),
    (["diarrhea", "loose stools", "vomiting"], "Gastroenterology"),
    (["breathless", "shortness of breath", "cannot breathe",
      "difficulty breathing"], "Pulmonology"),
    (["cough", "cold", "wheezing"], "Pulmonology"),
    (["sore throat", "ear pain", "blocked nose", "runny nose"], "ENT"),
    (["rash", "itching", "skin"], "Dermatology"),
    (["swelling of lips", "tongue swelling", "swollen tongue",
      "allergic reaction", "anaphylaxis"], "Allergy & Immunology"),
    (["urination", "urinary", "burning urination"], "Urology"),
    (["back pain", "shoulder pain", "ankle pain", "knee pain",
      "hip pain", "sprain", "fall", "fracture"], "Orthopedics"),
    (["head injury", "confusion", "concussion"], "Trauma"),
    (["nausea", "mild headache", "fever", "dizziness", "malaise"], "General Medicine"),
]


def _keyword_department(complaint: str) -> Optional[str]:
    if not complaint:
        return None
    text = complaint.lower()
    for keywords, dept in KEYWORD_TO_DEPT:
        for kw in keywords:
            if kw in text:
                return dept
    return None


def _load():
    global _triage_model, _dept_model, _loaded
    if _loaded:
        return
    _loaded = True

    triage_path = os.path.join(Config.ML_MODEL_DIR, "triage_model.joblib")
    dept_path = os.path.join(Config.ML_MODEL_DIR, "department_model.joblib")

    if not (os.path.exists(triage_path) and os.path.exists(dept_path)):
        _triage_model = None
        _dept_model = None
        return

    try:
        import joblib
        _triage_model = joblib.load(triage_path)
        _dept_model = joblib.load(dept_path)
    except Exception:
        _triage_model = None
        _dept_model = None


def is_available() -> bool:
    _load()
    return _triage_model is not None and _dept_model is not None


def predict(patient: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    _load()
    if _triage_model is None or _dept_model is None:
        return None

    complaint = patient.get("main_complaint") or ""
    X = pd.DataFrame({"complaint": [complaint]})

    level = str(_triage_model.predict(X)[0])

    # Try the keyword override first — more reliable for a small model.
    dept = _keyword_department(complaint)
    source = "keyword"
    if dept is None:
        dept = str(_dept_model.predict(X)[0])
        source = "ml"

    confidence = None
    if hasattr(_triage_model, "predict_proba"):
        try:
            confidence = float(max(_triage_model.predict_proba(X)[0]))
        except Exception:
            confidence = None

    return {
        "triage_level": level,
        "department": dept,
        "reason": f"Triage via ML ({level}); department via {source} ({dept})",
        "confidence": confidence,
    }