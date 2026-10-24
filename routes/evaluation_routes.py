"""Model evaluation dashboard — reads metrics JSON if training has been run."""
import json
import os
from functools import wraps

from flask import Blueprint, render_template, session, redirect, url_for, request

from config import Config

eval_bp = Blueprint("evaluation", __name__, url_prefix="/evaluation")


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("staff_logged_in"):
            return redirect(url_for("staff.login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


@eval_bp.route("/")
@login_required
def dashboard():
    metrics_path = os.path.join(Config.ML_MODEL_DIR, "metrics.json")
    if not os.path.exists(metrics_path):
        return render_template(
            "evaluation_dashboard.html",
            trained=False,
            message="Model not trained — dataset required.",
            metrics=None,
        )
    with open(metrics_path, "r", encoding="utf-8") as f:
        metrics = json.load(f)
    return render_template(
        "evaluation_dashboard.html",
        trained=True,
        metrics=metrics,
        message=None,
    )