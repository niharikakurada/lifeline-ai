"""
QUEUE GUARDIAN — patient-initiated reassessment while waiting.

Purpose:
  A patient's condition can change after initial screening. This module
  lets the patient signal "I am getting worse" and notifies staff
  IMMEDIATELY if any configured concerning keyword appears — WITHOUT
  waiting for the patient to complete the whole questionnaire.

Safety principles:
  - Never diagnose.
  - Never delay staff alerts waiting for more input.
  - Unknown input -> UNCERTAIN -> nurse review.
"""
import json
from typing import Any, Dict, List

from config import Config
from database.db import get_conn, transaction, now_iso, log_event
from triage import safety_rules, input_validation


# Fallback keywords used ONLY to decide whether to alert staff immediately.
# These are NOT clinical thresholds. They are routing hints.
_URGENT_CHANGE_KEYWORDS = [
    "worse", "getting worse", "cannot breathe", "can't breathe",
    "chest pain", "unconscious", "fainted", "bleeding heavily",
    "severe pain", "vomiting blood",
]


def _haystack(payload: Dict[str, Any]) -> str:
    return " ".join([
        str(payload.get("reported_change", "")),
        str(payload.get("new_symptoms", "")),
        str(payload.get("severity", "")),
    ]).lower()


def _should_alert_immediately(payload: Dict[str, Any]) -> bool:
    text = _haystack(payload)
    if payload.get("severity") == "worse":
        return True
    for kw in _URGENT_CHANGE_KEYWORDS:
        if kw in text:
            return True
    result = safety_rules.evaluate({"main_complaint": text})
    return result.has_emergency


def submit_reassessment(visit_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Store a reassessment and, if concerning, raise an UNCERTAIN/EMERGENCY alert.
    """
    clean, flags = input_validation.validate_reassessment(payload)
    immediate = _should_alert_immediately(clean)

    severity_for_alert = (
        "EMERGENCY" if immediate and clean["severity"] == "worse"
        else ("UNCERTAIN" if immediate else None)
    )

    reassessment_id = None
    with transaction() as conn:
        cur = conn.execute(
            "INSERT INTO reassessments "
            "(visit_id, reported_change, new_symptoms, severity, triggers_alert, created_at, status) "
            "VALUES (?,?,?,?,?,?,?)",
            (
                visit_id,
                clean["reported_change"],
                clean["new_symptoms"],
                clean["severity"],
                1 if immediate else 0,
                now_iso(),
                "NEW",
            ),
        )
        reassessment_id = cur.lastrowid

        if immediate:
            conn.execute(
                "INSERT INTO alerts "
                "(visit_id, severity, title, reasons, status, created_at) "
                "VALUES (?,?,?,?,?,?)",
                (
                    visit_id,
                    severity_for_alert,
                    "Queue Guardian: condition worsened while waiting",
                    json.dumps([
                        "Reported change: " + (clean["reported_change"] or "—"),
                        "New symptoms: " + (clean["new_symptoms"] or "—"),
                        "Severity: " + clean["severity"],
                    ]),
                    "OPEN",
                    now_iso(),
                ),
            )

    log_event("queue_guardian.reassessment", visit_id, {
        "reassessment_id": reassessment_id,
        "immediate_alert": immediate,
        "severity": clean["severity"],
    })

    return {
        "reassessment_id": reassessment_id,
        "immediate_alert": immediate,
        "severity_for_alert": severity_for_alert,
        "data_quality_flags": flags,
        "message": (
            "Staff have been alerted immediately. Please stay where you are; "
            "a nurse will come to you."
            if immediate
            else "Your update has been recorded. A nurse will review it."
        ),
    }


def list_open_reassessments(limit: int = 200) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT r.*, v.patient_name, v.main_complaint "
            "FROM reassessments r "
            "LEFT JOIN visits v ON v.visit_id = r.visit_id "
            "WHERE r.status IN ('NEW','ACK') "
            "ORDER BY r.reassessment_id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_reassessment_status(reassessment_id: int, status: str, staff_notes: str = "") -> None:
    valid = {"NEW", "ACK", "RESOLVED"}
    if status not in valid:
        raise ValueError(f"Invalid status: {status}")
    with transaction() as conn:
        conn.execute(
            "UPDATE reassessments SET status = ? WHERE reassessment_id = ?",
            (status, reassessment_id),
        )
        if staff_notes:
            conn.execute(
                "INSERT INTO audit_log (event_type, visit_id, details, created_at) "
                "SELECT 'queue_guardian.staff_note', visit_id, ?, ? "
                "FROM reassessments WHERE reassessment_id = ?",
                (json.dumps({"notes": staff_notes}), now_iso(), reassessment_id),
            )