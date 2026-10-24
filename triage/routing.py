"""Conservative routing logic. ML CANNOT override a mandatory emergency rule."""
from typing import Any, Dict, List, Optional


def decide_route(patient: Dict[str, Any],
                 rule_result: Any,
                 ml_result: Optional[Dict[str, Any]],
                 data_quality_flags: List[str],
                 hard_errors: List[str]) -> Dict[str, Any]:

    reasons: List[str] = []
    ml_dept = ml_result.get("department") if ml_result else None

    # ---------- 1) EMERGENCY ----------
    if rule_result.has_emergency:
        reasons.extend(rule_result.reasons)
        return {
            "route": "EMERGENCY",
            "triage_level": "LEVEL_1",
            "recommended_dept": ml_dept,
            "reasons": reasons,
            "warning_signs": [t["reason"] for t in rule_result.triggered],
            "data_quality_flags": data_quality_flags,
            "immediate_staff_review": True,
            "ml_used": False,
            "message": "Emergency warning signs detected. Alerting nurse/emergency team NOW. "
                       "Do NOT wait for a token.",
        }

    # ---------- 2) UNCERTAIN ----------
    uncertain_reasons: List[str] = []

    if rule_result.has_unconfigured_critical:
        uncertain_reasons.append(
            "One or more mandatory safety rules are not yet configured. "
            "Cannot safely classify this case."
        )
        uncertain_reasons.extend(rule_result.unconfigured)

    missing_vitals = [
        f for f in ("systolic_bp", "pulse", "temperature_c", "respiratory_rate", "spo2")
        if patient.get(f) is None
    ]
    if missing_vitals:
        uncertain_reasons.append(
            "Missing or invalid vital signs: " + ", ".join(missing_vitals)
        )

    complaint = (patient.get("main_complaint") or "").strip()
    if len(complaint) < 3:
        uncertain_reasons.append("Main complaint is empty or too short to interpret.")

    if hard_errors:
        uncertain_reasons.extend(hard_errors)

    if ml_result is None:
        uncertain_reasons.append(
            "ML triage model is not available (dataset not yet trained). "
            "Conservative default: nurse review."
        )

    if uncertain_reasons:
        return {
            "route": "UNCERTAIN",
            "triage_level": None,
            "recommended_dept": ml_dept,
            "reasons": uncertain_reasons,
            "warning_signs": [],
            "data_quality_flags": data_quality_flags,
            "immediate_staff_review": True,
            "ml_used": False,
            "message": "Cannot assess — send to nurse now.",
        }

    # ---------- 3) ROUTINE ----------
    if ml_result and ml_result.get("triage_level") in ("LEVEL_4", "LEVEL_5"):
        reasons.append(f"ML model: {ml_result.get('reason', 'low urgency')}")
        return {
            "route": "ROUTINE",
            "triage_level": ml_result.get("triage_level"),
            "recommended_dept": ml_result.get("department"),
            "reasons": reasons,
            "warning_signs": [],
            "data_quality_flags": data_quality_flags,
            "immediate_staff_review": False,
            "ml_used": True,
            "message": "Routine OPD registration. This screening does NOT guarantee you are medically safe — "
                       "tell staff immediately if you feel worse.",
        }

    # ML says higher urgency but no explicit emergency rule -> nurse review
    return {
        "route": "UNCERTAIN",
        "triage_level": None,
        "recommended_dept": ml_dept,
        "reasons": ["ML model indicates elevated urgency without a configured emergency rule."],
        "warning_signs": [],
        "data_quality_flags": data_quality_flags,
        "immediate_staff_review": True,
        "ml_used": True,
        "message": "Cannot assess — send to nurse now.",
    }