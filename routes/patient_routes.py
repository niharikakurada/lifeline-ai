"""Patient-facing kiosk routes."""
import uuid
import json
from flask import (
    Blueprint, render_template, request, redirect, url_for, session, jsonify,
)

from config import Config
from database.db import transaction, get_conn, now_iso, log_event
from triage import assessment_service
from triage.emergency_catalogue import get_categories, get_category_by_id
from ml import model_service
from tokens import token_service
from queue_guardian import reassessment_service

patient_bp = Blueprint("patient", __name__)

# ---------- BACKEND SAFETY GUARD ----------

@patient_bp.before_request
def enforce_staff_assessment():

    protected_endpoints = {
        "patient.assistant",
        "patient.assess",
        "patient.result",
        "patient.reassess",
        "patient.avatar_chat",
        "patient.avatar_submit",
    }

    if request.endpoint not in protected_endpoints:
        return None

    visit_id = session.get("visit_id")

    if not visit_id:
        return None

    with get_conn() as conn:
        visit = conn.execute(
            "SELECT cannot_communicate FROM visits "
            "WHERE visit_id = ?",
            (visit_id,),
        ).fetchone()

    if visit is None:
        session.pop("visit_id", None)
        session.pop("last_decision", None)
        session.pop("last_token", None)
        return redirect(url_for("patient.welcome"))

    if visit["cannot_communicate"] == 1:

        session.pop("last_decision", None)
        session.pop("last_token", None)

        if request.is_json:
            return jsonify({
                "error": "staff_assessment_required",
                "message": "Please contact hospital staff directly."
            }), 409

        return render_template("staff_assistance.html"), 403

    return None




@patient_bp.route("/")
def welcome():
    return render_template("welcome.html", hospital_name=Config.HOSPITAL_NAME)

# ---------- EMERGENCY SOS ----------
@patient_bp.route("/emergency-sos", methods=["POST"])
def emergency_sos():
    visit_id = str(uuid.uuid4())
    timestamp = now_iso()

    try:
        with transaction() as conn:
            conn.execute(
                """
                INSERT INTO visits (
                    visit_id, main_complaint,
                    created_at, route, is_demo
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    visit_id,
                    "Emergency SOS request",
                    timestamp,
                    "EMERGENCY",
                    1
                )
            )

            conn.execute(
                """
                INSERT INTO alerts (
                    visit_id, severity, title,
                    reasons, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    visit_id,
                    "EMERGENCY",
                    "SOS - Immediate assistance requested",
                    json.dumps([
                        "Emergency kiosk SOS activated",
                        "Staff assessment required"
                    ]),
                    "OPEN",
                    timestamp
                )
            )

        return jsonify({
            "success": True,
            "visit_id": visit_id
        })

    except Exception:
        return jsonify({
            "success": False,
            "message": "Unable to send SOS request"
        }), 500




# ---------- AVATAR (live voice) ----------
@patient_bp.route("/avatar")
def avatar_chat():
    return render_template("avatar_chat.html")


@patient_bp.route("/avatar/submit", methods=["POST"])
def avatar_submit():
    """Receives the data the live avatar collected and runs the same safety engine."""
    raw = request.form.get("avatar_payload") or "{}"
    try:
        data = json.loads(raw)
    except Exception:
        data = {}

    visit_id = str(uuid.uuid4())

    complaint_parts = [
        data.get("complaint", ""),
        ("Duration: " + data["duration"]) if data.get("duration") else "",
    ]
    complaint = " | ".join([p for p in complaint_parts if p])

    history = data.get("history", "")
    medications = data.get("medications", "")

    with transaction() as conn:
        conn.execute(
            "INSERT INTO visits (visit_id, patient_name, patient_age, patient_sex, "
            "patient_type, main_complaint, medical_history, medications, "
            "created_at, route, is_demo) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                visit_id,
                data.get("name", "") or "UNKNOWN",
                _safe_age(data.get("age")),
                "",
                "new",
                complaint,
                history,
                medications,
                now_iso(),
                "PENDING",
                1 if Config.DEMO_MODE else 0,
            ),
        )
        conn.execute(
            "INSERT INTO vitals (visit_id, recorded_at) VALUES (?, ?)",
            (visit_id, now_iso()),
        )

    session["visit_id"] = visit_id
    log_event("patient.registered_via_avatar", visit_id, {"collected_keys": list(data.keys())})

    if data.get("force_emergency"):
        decision = {
            "route": "EMERGENCY",
            "triage_level": "LEVEL_1",
            "recommended_dept": None,
            "reasons": ["Emergency keyword captured during live avatar conversation."],
            "warning_signs": ["Emergency phrase detected in patient speech."],
            "data_quality_flags": [],
            "immediate_staff_review": True,
            "ml_used": False,
            "message": "Emergency warning sign detected during conversation. Alerting staff NOW.",
        }
    else:
        payload = {
            "patient_name": data.get("name"),
            "patient_age": data.get("age"),
            "patient_sex": "",
            "patient_type": "new",
            "main_complaint": complaint,
            "medical_history": history,
            "medications": medications,
        }
        decision = assessment_service.assess(payload, model_service=model_service)

    with transaction() as conn:
        conn.execute(
            "UPDATE visits SET route = ?, triage_level = ?, recommended_dept = ?, "
            "data_quality_flags = ?, reasons = ? WHERE visit_id = ?",
            (
                decision["route"],
                decision.get("triage_level"),
                decision.get("recommended_dept"),
                json.dumps(decision.get("data_quality_flags", [])),
                json.dumps(decision.get("reasons", [])),
                visit_id,
            ),
        )
        if decision["route"] in ("EMERGENCY", "UNCERTAIN"):
            conn.execute(
                "INSERT INTO alerts (visit_id, severity, title, reasons, status, created_at) "
                "VALUES (?,?,?,?,?,?)",
                (
                    visit_id,
                    decision["route"],
                    "Live avatar screening: " + decision["route"].title(),
                    json.dumps(decision.get("reasons", [])),
                    "OPEN",
                    now_iso(),
                ),
            )

    session["last_decision"] = decision
    return redirect(url_for("patient.result"))


def _safe_age(v):
    try:
        if v is None or v == "":
            return None
        n = int(float(v))
        return n if 0 <= n <= 120 else None
    except (TypeError, ValueError):
        return None





# ---------- MANUAL FORM PATH ----------

@patient_bp.route("/patient/new", methods=["GET", "POST"])
def patient_form():
    if request.method == "GET":
        mode = request.args.get("mode", "patient")

        if mode not in ("patient", "attendant"):
            mode = "patient"

        return render_template(
            "patient_form.html",
            mode=mode,
            concern_categories=get_categories()
        )

    payload = request.form.to_dict()
    visit_id = str(uuid.uuid4())
    concern_category_id = payload.get(
        "concern_category", ""
    ).strip()

    selected_category = (
        get_category_by_id(concern_category_id)
        if concern_category_id else None
    )

    concern_category_id = (
        selected_category["id"]
        if selected_category else None
    )

    concern_category_name = (
        selected_category["display_name"]
        if selected_category else None
    )

    reporter_mode = payload.get("reporter_mode", "patient")

    if reporter_mode not in ("patient", "attendant"):
        reporter_mode = "patient"

    is_attendant = reporter_mode == "attendant"

    attendant_name = (
        payload.get("attendant_name", "").strip()[:100]
        if is_attendant else None
    )

    attendant_relationship = (
        payload.get("attendant_relationship", "").strip()[:50]
        if is_attendant else None
    )

    attendant_phone = (
        payload.get("attendant_phone", "").strip()[:15]
        if is_attendant else None
    )

    cannot_communicate = int(
        is_attendant
        and payload.get("cannot_communicate") == "1"
    )

    with transaction() as conn:

        conn.execute(
            "INSERT INTO visits (visit_id, patient_name, patient_age, "
            "patient_sex, patient_type, main_complaint, medical_history, "
            "medications, created_at, route, is_demo, reporter_mode, "
            "attendant_name, attendant_relationship, attendant_phone, "
                       "cannot_communicate, concern_category_id, "
            "concern_category_name) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                visit_id,
                payload.get("patient_name", ""),
                _safe_age(payload.get("patient_age")),
                payload.get("patient_sex", ""),
                payload.get("patient_type", "new"),
                payload.get("main_complaint", ""),
                payload.get("medical_history", ""),
                payload.get("medications", ""),
                now_iso(),
                "PENDING",
                1 if Config.DEMO_MODE else 0,
                reporter_mode,
                attendant_name,
                attendant_relationship,
                 attendant_phone,
                cannot_communicate,
                concern_category_id,
                concern_category_name,
            ),
        )

        conn.execute(
            "INSERT INTO vitals (visit_id, systolic_bp, diastolic_bp, pulse, "
            "temperature_c, respiratory_rate, spo2, recorded_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                visit_id,
                payload.get("systolic_bp") or None,
                payload.get("diastolic_bp") or None,
                payload.get("pulse") or None,
                payload.get("temperature_c") or None,
                payload.get("respiratory_rate") or None,
                payload.get("spo2") or None,
                now_iso(),
            ),
        )
    
        if cannot_communicate:
            reasons = [
                "Attendant reports patient cannot communicate.",
                "Direct staff assessment requested."
            ]

            conn.execute(
                "UPDATE visits SET route = ?, reasons = ? "
                "WHERE visit_id = ?",
                (
                    "UNCERTAIN",
                    json.dumps(reasons),
                    visit_id,
                ),
            )

            conn.execute(
                "INSERT INTO alerts "
                "(visit_id, severity, title, reasons, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    visit_id,
                    "UNCERTAIN",
                    "Attendant Mode - Staff assistance required",
                    json.dumps(reasons),
                    "OPEN",
                    now_iso(),
                ),
            )


    session["visit_id"] = visit_id
    session.pop("last_decision", None)
    session.pop("last_token", None)

    
    log_event("patient.registered", visit_id)

    if cannot_communicate:
        return render_template("staff_assistance.html")

    return redirect(url_for("patient.assistant"))




@patient_bp.route("/assistant")
def assistant():
    visit_id = session.get("visit_id")
    if not visit_id:
        return redirect(url_for("patient.welcome"))
    return render_template("assistant.html", visit_id=visit_id)


@patient_bp.route("/assess", methods=["POST"])
def assess():
    visit_id = session.get("visit_id")
    if not visit_id:
        return jsonify({"error": "no_active_visit"}), 400

    extra = request.form.get("assistant_notes", "")
    if not extra and request.is_json:
        extra = (request.json or {}).get("assistant_notes", "")

    with get_conn() as conn:
        row = conn.execute("SELECT * FROM visits WHERE visit_id = ?", (visit_id,)).fetchone()
        vrow = conn.execute("SELECT * FROM vitals WHERE visit_id = ?", (visit_id,)).fetchone()
    visit = dict(row) if row else {}
    vitals = dict(vrow) if vrow else {}

    payload = {
        "patient_name": visit.get("patient_name"),
        "patient_age": visit.get("patient_age"),
        "patient_sex": visit.get("patient_sex"),
        "patient_type": visit.get("patient_type"),
        "main_complaint": (visit.get("main_complaint") or "") + " " + (extra or ""),
        "medical_history": visit.get("medical_history"),
        "medications": visit.get("medications"),
        "systolic_bp": vitals.get("systolic_bp"),
        "diastolic_bp": vitals.get("diastolic_bp"),
        "pulse": vitals.get("pulse"),
        "temperature_c": vitals.get("temperature_c"),
        "respiratory_rate": vitals.get("respiratory_rate"),
        "spo2": vitals.get("spo2"),
    }

    decision = assessment_service.assess(payload, model_service=model_service)

    with transaction() as conn:
        conn.execute(
            "UPDATE visits SET route = ?, triage_level = ?, recommended_dept = ?, "
            "data_quality_flags = ?, reasons = ? WHERE visit_id = ?",
            (
                decision["route"],
                decision.get("triage_level"),
                decision.get("recommended_dept"),
                json.dumps(decision.get("data_quality_flags", [])),
                json.dumps(decision.get("reasons", [])),
                visit_id,
            ),
        )
        if decision["route"] in ("EMERGENCY", "UNCERTAIN"):
            conn.execute(
                "INSERT INTO alerts (visit_id, severity, title, reasons, status, created_at) "
                "VALUES (?,?,?,?,?,?)",
                (
                    visit_id,
                    decision["route"],
                    "Kiosk screening: " + decision["route"].title(),
                    json.dumps(decision.get("reasons", [])),
                    "OPEN",
                    now_iso(),
                ),
            )

    session["last_decision"] = decision
    return redirect(url_for("patient.result"))


@patient_bp.route("/result")
def result():
    decision = session.get("last_decision")
    visit_id = session.get("visit_id")
    if not decision or not visit_id:
        return redirect(url_for("patient.welcome"))

    # Routine patients must not receive kiosk tokens.
    token = None
    session.pop("last_token", None)

    return render_template(
        "assessment_result.html",
        decision=decision,
        visit_id=visit_id,
        token=token,
    )


@patient_bp.route("/reassess", methods=["POST"])
def reassess():
    visit_id = session.get("visit_id")
    if not visit_id:
        return jsonify({"error": "no_active_visit"}), 400
    payload = request.form.to_dict() or (request.json or {})
    result = reassessment_service.submit_reassessment(visit_id, payload)
    return jsonify(result)


@patient_bp.route("/start_over")
def start_over():
    session.clear()
    return redirect(url_for("patient.welcome"))