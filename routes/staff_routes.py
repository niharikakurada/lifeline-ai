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
                   v.cannot_communicate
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
                   v.cannot_communicate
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