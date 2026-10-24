"""Validate patient inputs. Never silently 'fix' suspicious values."""
from typing import Any, Dict, List, Tuple


# Plausible physiological ranges ONLY for detecting garbage input.
# These are NOT clinical decision thresholds — they are sanity bounds.
SANITY_BOUNDS = {
    "systolic_bp":      (40, 300),
    "diastolic_bp":     (20, 200),
    "pulse":            (20, 250),
    "temperature_c":    (30.0, 45.0),
    "respiratory_rate": (4, 80),
    "spo2":             (50, 100),
}

FIELD_LABELS = {
    "systolic_bp": "Systolic blood pressure",
    "diastolic_bp": "Diastolic blood pressure",
    "pulse": "Pulse",
    "temperature_c": "Temperature",
    "respiratory_rate": "Respiratory rate",
    "spo2": "Oxygen saturation",
}


def _to_float(v: Any):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return "INVALID"


def validate_patient(payload: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str], List[str]]:
    """
    Returns (clean_payload, data_quality_flags, hard_errors).
    - clean_payload: only valid, plausible values retained (invalid ones set to None and flagged)
    - data_quality_flags: warnings (missing, invalid, suspicious)
    - hard_errors: blocking problems that prevent even starting an assessment
    """
    flags: List[str] = []
    errors: List[str] = []
    clean: Dict[str, Any] = {}

    # Name
    name = (payload.get("patient_name") or "").strip()
    if not name:
        clean["patient_name"] = "UNKNOWN"
        flags.append("Patient name not provided (marked UNKNOWN).")
    elif len(name) > 100:
        clean["patient_name"] = name[:100]
        flags.append("Patient name truncated to 100 characters.")
    else:
        clean["patient_name"] = name

    # Age
    age_raw = payload.get("patient_age")
    age = _to_float(age_raw)
    if age is None:
        clean["patient_age"] = None
        flags.append("Age not provided.")
    elif age == "INVALID" or not (0 <= age <= 120):
        clean["patient_age"] = None
        flags.append(f"Age '{age_raw}' is not a plausible value (0-120). Treated as missing.")
    else:
        clean["patient_age"] = int(age)

    # Sex (optional)
    sex = (payload.get("patient_sex") or "").strip().lower()
    clean["patient_sex"] = sex if sex in ("male", "female", "other", "") else ""

    # Patient type
    ptype = (payload.get("patient_type") or "").strip().lower()
    clean["patient_type"] = ptype if ptype in ("new", "returning") else "new"

    # Free text fields — sanitize length
    for field, maxlen in [
        ("main_complaint", 2000),
        ("medical_history", 2000),
        ("medications", 1000),
    ]:
        val = (payload.get(field) or "").strip()
        clean[field] = val[:maxlen]
        if not val and field == "main_complaint":
            flags.append("Main complaint is empty.")

    # Vitals
    vitals: Dict[str, Any] = {}
    for field, (lo, hi) in SANITY_BOUNDS.items():
        raw = payload.get(field)
        val = _to_float(raw)
        if val is None:
            vitals[field] = None
            flags.append(f"{FIELD_LABELS[field]} missing.")
        elif val == "INVALID":
            vitals[field] = None
            flags.append(
                f"{FIELD_LABELS[field]} value '{raw}' is not numeric — treated as invalid/missing."
            )
        elif not (lo <= val <= hi):
            vitals[field] = None
            flags.append(
                f"{FIELD_LABELS[field]} value {val} is outside plausible range ({lo}-{hi}). "
                f"Treated as invalid; verify manually."
            )
        else:
            vitals[field] = val

    # Cross-field plausibility: systolic must exceed diastolic if both present
    sbp, dbp = vitals.get("systolic_bp"), vitals.get("diastolic_bp")
    if sbp is not None and dbp is not None and sbp <= dbp:
        flags.append("Systolic BP is not greater than diastolic BP — both treated as invalid.")
        vitals["systolic_bp"] = None
        vitals["diastolic_bp"] = None

    clean.update(vitals)
    clean["_data_quality_flags"] = flags
    return clean, flags, errors


def validate_reassessment(payload: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    flags: List[str] = []
    clean = {
        "reported_change": (payload.get("reported_change") or "").strip()[:2000],
        "new_symptoms":    (payload.get("new_symptoms") or "").strip()[:2000],
        "severity":        (payload.get("severity") or "").strip().lower(),
    }
    if clean["severity"] not in ("worse", "same", "better"):
        clean["severity"] = "same"
        flags.append("Severity not recognised; defaulted to 'same'.")
    return clean, flags