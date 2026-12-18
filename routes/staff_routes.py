"""Staff/nurse dashboard routes with demo authentication."""
from functools import wraps
from flask import (
    Blueprint, render_template, request, redirect, url_for, session, jsonify,
)

from config import Config
from database.db import get_conn, transaction, now_iso
from queue_guardian import reassessment_service

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("staff_logged_in"):
            return redirect(url_for("staff.login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


@staff_bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        u = request.form.get("username", "")
        p = request.form.get("password", "")
        if u == Config.STAFF_USERNAME and p == Config.STAFF_PASSWORD:
            session["staff_logged_in"] = True
            nxt = request.args.get("next") or url_for("staff.dashboard")
            return redirect(nxt)
        error = "Invalid credentials."
    return render_template("staff_login.html", error=error)


@staff_bp.route("/logout")
def logout():
    session.pop("staff_logged_in", None)
    return redirect(url_for("staff.login"))


@staff_bp.route("/")
@login_required
def dashboard():
    with get_conn() as conn:
        
        alerts = [dict(r) for r in conn.execute(
            """
            SELECT a.*,
                   v.patient_name,
                   v.reporter_mode,
                   v.attendant_name,
                   v.attendant_relationship,
                   v.cannot_communicate,
v.concern_category_name
            FROM alerts a
            LEFT JOIN visits v ON a.visit_id = v.visit_id
            WHERE a.status IN ('OPEN', 'ACK')
            ORDER BY CASE a.severity
                WHEN 'EMERGENCY' THEN 0 ELSE 1 END,
                a.alert_id DESC
            LIMIT 100
            """
        ).fetchall()]

        tokens = [dict(r) for r in conn.execute(
            "SELECT * FROM tokens WHERE status = 'WAITING' ORDER BY token_id ASC LIMIT 200"
        ).fetchall()]
        reassessments = reassessment_service.list_open_reassessments()
    return render_template(
        "staff_dashboard.html",
        alerts=alerts,
        tokens=tokens,
        reassessments=reassessments,
    )


@staff_bp.route("/api/feed")
@login_required
def api_feed():
    with get_conn() as conn:
        
        alerts = [dict(r) for r in conn.execute(
            """
            SELECT a.*,
                   v.patient_name,
                   v.reporter_mode,
                   v.attendant_name,
                   v.attendant_relationship,
                   v.cannot_communicate,
v.concern_category_name
            FROM alerts a
            LEFT JOIN visits v ON a.visit_id = v.visit_id
            WHERE a.status IN ('OPEN', 'ACK')
            ORDER BY CASE a.severity
                WHEN 'EMERGENCY' THEN 0 ELSE 1 END,
                a.alert_id DESC
            LIMIT 100
            """
        ).fetchall()]

        tokens = [dict(r) for r in conn.execute(
            "SELECT * FROM tokens WHERE status = 'WAITING' ORDER BY token_id ASC LIMIT 200"
        ).fetchall()]
        reassessments = reassessment_service.list_open_reassessments()
    return jsonify({"alerts": alerts, "tokens": tokens, "reassessments": reassessments})


@staff_bp.route("/alert/<int:alert_id>/ack", methods=["POST"])
@login_required
def ack_alert(alert_id):
    with transaction() as conn:
        conn.execute(
            "UPDATE alerts SET status = 'ACK', acknowledged_at = ? WHERE alert_id = ?",
            (now_iso(), alert_id),
        )
    return jsonify({"ok": True})


@staff_bp.route("/alert/<int:alert_id>/resolve", methods=["POST"])
@login_required
def resolve_alert(alert_id):
    notes = (request.form.get("notes") or "").strip()
    outcome = (request.form.get("outcome") or "").strip()
    with transaction() as conn:
        conn.execute(
            "UPDATE alerts SET status = 'RESOLVED', resolved_at = ?, "
            "staff_notes = ?, nurse_outcome = ? WHERE alert_id = ?",
            (now_iso(), notes, outcome, alert_id),
        )
    return jsonify({"ok": True})


@staff_bp.route("/reassessment/<int:rid>/resolve", methods=["POST"])
@login_required
def resolve_reassessment(rid):
    reassessment_service.update_reassessment_status(
        rid, "RESOLVED", staff_notes=request.form.get("notes", "")
    )
    return jsonify({"ok": True})

@staff_bp.route(
    "/alert/<int:alert_id>/emergency-token",
    methods=["POST"]
)
@login_required
def issue_emergency_token(alert_id):

    from datetime import datetime, timezone

    if not Config.DEMO_MODE:
        return jsonify({
            "error": "Prototype feature only"
        }), 403

    if request.form.get("confirmed") != "1":
        return jsonify({
            "error": "Staff confirmation required"
        }), 400

    doctor = request.form.get("doctor", "").strip()[:100]
    department = request.form.get("department", "").strip()[:100]
    room = request.form.get("room", "").strip()[:30]
    floor = request.form.get("floor", "").strip()[:30]

    if not all([doctor, department, room, floor]):
        return jsonify({
            "error": "All assignment fields are required"
        }), 400

    with transaction() as conn:

        alert = conn.execute(
            "SELECT a.*, v.is_demo FROM alerts a "
            "JOIN visits v ON a.visit_id = v.visit_id "
            "WHERE a.alert_id = ?",
            (alert_id,)
        ).fetchone()

        if not alert or alert["status"] != "ACK":
            return jsonify({
                "error": "Acknowledged alert required"
            }), 409

        if not alert["is_demo"]:
            return jsonify({
                "error": "Demo visits only"
            }), 403

        visit_id = alert["visit_id"]

        existing = conn.execute(
            "SELECT token_number FROM tokens "
            "WHERE visit_id = ? AND queue_category = ?",
            (visit_id, "EMERGENCY")
        ).fetchone()

        if existing:
            return jsonify({
                "ok": True,
                "token_number": existing["token_number"],
                "receipt_url": url_for(
                    "token.receipt", visit_id=visit_id
                )
            })

        day = datetime.now(timezone.utc).strftime("%Y%m%d")
        prefix = f"EMG-{day}-"

        row = conn.execute(
            "SELECT MAX(CAST(SUBSTR(token_number, ?) "
            "AS INTEGER)) AS last_seq FROM tokens "
            "WHERE token_number LIKE ?",
            (len(prefix) + 1, prefix + "%")
        ).fetchone()

        sequence = (row["last_seq"] or 0) + 1
        token_number = f"{prefix}{sequence:04d}"

        conn.execute(
            "INSERT INTO tokens "
            "(token_number, visit_id, queue_category, "
            "department, status, created_at, "
            "assigned_doctor, room_number, floor_number) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (
                token_number,
                visit_id,
                "EMERGENCY",
                department,
                "CALLED",
                now_iso(),
                doctor,
                room,
                floor,
            )
        )

        conn.execute(
            "UPDATE alerts SET reviewed_at = ?, "
            "nurse_outcome = ? WHERE alert_id = ?",
            (
                now_iso(),
                "Demo emergency assignment confirmed",
                alert_id
            )
        )

    return jsonify({
        "ok": True,
        "token_number": token_number,
        "receipt_url": url_for(
            "token.receipt", visit_id=visit_id
        )
    })
