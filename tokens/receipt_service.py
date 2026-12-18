
"""
Build receipt payload for printable hospital receipts.

Safety & privacy:
- Never include symptoms, vitals, or medical history.
- Use staff-confirmed department for emergency tokens.
- Mark demo receipts as PROTOTYPE.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any

from config import Config


DISCLAIMER = (
    "This receipt is issued by a screening prototype. "
    "It is NOT a diagnosis and does NOT guarantee that "
    "you are medically safe. If your condition worsens, "
    "tell hospital staff IMMEDIATELY."
)

ROUTINE_INSTRUCTIONS = [
    "Please wait in the OPD waiting area for your token to be called.",
    "Keep this receipt with you.",
    "If you feel worse while waiting, tell hospital staff.",
]

EMERGENCY_NOTICE = (
    "URGENT: Please contact hospital staff immediately. "
    "Do NOT wait for a token or payment."
)


def _safe(value: Any, default: str = "") -> str:
    if value is None:
        return default

    s = str(value).strip()
    return s if s else default


def _short_name(full_name: str, max_len: int = 40) -> str:
    full_name = _safe(full_name, "PATIENT")

    return (
        full_name
        if len(full_name) <= max_len
        else full_name[:max_len - 1] + "…"
    )


def _format_timestamp(ts: Optional[str]) -> str:
    if ts:
        try:
            clean = ts.replace("Z", "+00:00")
            dt = datetime.fromisoformat(clean)

            return dt.astimezone(timezone.utc).strftime(
                "%Y-%m-%d %H:%M UTC"
            )

        except (ValueError, TypeError):
            pass

    return datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M UTC"
    )


def build_receipt(
    visit: Dict[str, Any],
    token: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:

    visit = visit or {}
    token = token or {}

    route = _safe(
        visit.get("route"), "UNKNOWN"
    ).upper()

    # ---------- Receipt type ----------

    if token and token.get("token_number"):

        receipt_kind = (
            "EMERGENCY_TOKEN"
            if token.get("queue_category") == "EMERGENCY"
            else "ROUTINE_TOKEN"
        )

        token_number = _safe(token.get("token_number"))

        queue_category = _safe(
            token.get("queue_category"), "OPD"
        )

    else:

        receipt_kind = (
            "INTERNAL_TRACKING"
            if route == "EMERGENCY"
            else "UNCATEGORISED"
        )

        token_number = None
        queue_category = None

    # ---------- Department ----------

    if receipt_kind == "EMERGENCY_TOKEN":

        department = _safe(
            token.get("department")
        ) or None

    else:

        department = _safe(
            visit.get("recommended_dept")
        ) or None

        if not department and token:
            department = _safe(
                token.get("department")
            ) or None

    if department and department.lower() in (
        "unknown", "none", "null"
    ):
        department = None

    # ---------- Triage level ----------

    triage_level = _safe(
        visit.get("triage_level")
    ) or None

    # ---------- Notices ----------

    notices = []

    if receipt_kind == "EMERGENCY_TOKEN":

        notices.append(
            "Staff-confirmed demonstration assignment. "
            "Do not wait for a token or payment to receive care."
        )

    elif receipt_kind == "ROUTINE_TOKEN":

        notices.extend(ROUTINE_INSTRUCTIONS)

    else:

        notices.append(
            "This record is for internal tracking only "
            "and is not an OPD token."
        )

    if (
        route in ("EMERGENCY", "UNCERTAIN")
        or receipt_kind == "EMERGENCY_TOKEN"
    ):
        notices.insert(0, EMERGENCY_NOTICE)

    notices.append(DISCLAIMER)

    # ---------- Receipt payload ----------

    return {
        "hospital_name": Config.HOSPITAL_NAME,

        "is_demo": Config.DEMO_MODE,

        "prototype_notice": (
            "PROTOTYPE RECEIPT — NOT FOR CLINICAL USE"
            if Config.DEMO_MODE else ""
        ),

        "patient_name": _short_name(
            visit.get("patient_name")
        ),

        "visit_id": _safe(
            visit.get("visit_id"), "—"
        ),

        "receipt_kind": receipt_kind,

        "token_number": token_number,

        "queue_category": queue_category,

        "department": department,

        "triage_level": triage_level,

        "token_status": _safe(
            token.get("status")
        ) or None,

        "assigned_doctor": token.get("assigned_doctor"),

        "room_number": token.get("room_number"),

        "floor_number": token.get("floor_number"),

        "issued_at": _format_timestamp(
            token.get("created_at")
            or visit.get("created_at")
        ),

        "printed_at": datetime.now(
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M UTC"),

        "route": route,

        "immediate_staff_review": (
            route in ("EMERGENCY", "UNCERTAIN")
            or receipt_kind == "EMERGENCY_TOKEN"
        ),

        "notices": notices,
    }
