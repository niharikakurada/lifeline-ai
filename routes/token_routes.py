
"""Token + receipt routes."""

from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    abort,
)

from database.db import get_conn
from tokens import token_service, receipt_service


token_bp = Blueprint("token", __name__)


@token_bp.route("/receipt/<visit_id>")
def receipt(visit_id):

    # Restrict access to authenticated staff
    # or the current patient session.
    if (
        not session.get("staff_logged_in")
        and session.get("visit_id") != visit_id
    ):
        abort(403)

    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM visits WHERE visit_id = ?",
            (visit_id,)
        ).fetchone()

    if not row:
        abort(404)

    visit = dict(row)

    token = token_service.get_token_for_visit(visit_id)

    payload = receipt_service.build_receipt(
        visit, token
    )

    return render_template(
        "token_receipt.html",
        receipt=payload
    )


@token_bp.route("/receipt/current")
def current_receipt():

    visit_id = session.get("visit_id")

    if not visit_id:
        return redirect(url_for("patient.welcome"))

    return redirect(
        url_for("token.receipt", visit_id=visit_id)
    )


@token_bp.route("/receipt/<visit_id>/print")
def print_view(visit_id):

    return receipt(visit_id)
