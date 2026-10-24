"""LIFE-LINE AI Flask app."""
import os
import json
import shutil
from datetime import datetime, timezone
from flask import Flask, jsonify, session, redirect, url_for

from config import Config
from database.db import init_db, log_event
from routes.patient_routes import patient_bp
from routes.staff_routes import staff_bp
from routes.token_routes import token_bp
from routes.evaluation_routes import eval_bp


def _ensure_runtime_dirs():
    for d in [Config.ML_MODEL_DIR,
              os.path.join(os.path.dirname(Config.ML_MODEL_DIR), "datasets"),
              os.path.dirname(Config.DATABASE_PATH)]:
        if d:
            os.makedirs(d, exist_ok=True)


def _ensure_rules_file():
    rules_path = Config.TRIAGE_RULES_PATH
    example_path = rules_path.replace(".json", ".example.json")
    if not os.path.exists(rules_path) and os.path.exists(example_path):
        shutil.copyfile(example_path, rules_path)
    dept_path = Config.DEPARTMENT_MAPPING_PATH
    dept_example = dept_path.replace(".json", ".example.json")
    if not os.path.exists(dept_path) and os.path.exists(dept_example):
        shutil.copyfile(dept_example, dept_path)


def _ensure_db():
    if not os.path.exists(Config.DATABASE_PATH):
        init_db(Config.SCHEMA_PATH)


def create_app():
    _ensure_runtime_dirs()
    _ensure_rules_file()
    _ensure_db()
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.secret_key = Config.SECRET_KEY
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.register_blueprint(patient_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(token_bp)
    app.register_blueprint(eval_bp)

    @app.route("/healthz")
    def healthz():
        from ml import model_service
        return jsonify({"status": "ok", "demo_mode": Config.DEMO_MODE,
                        "ml_available": model_service.is_available(),
                        "hospital": Config.HOSPITAL_NAME,
                        "timestamp": datetime.now(timezone.utc).isoformat()})

    @app.route("/config-status")
    def config_status():
        with open(Config.TRIAGE_RULES_PATH, "r", encoding="utf-8") as f:
            rules = json.load(f)
        unconfigured = []
        for r in rules.get("critical_rules", []):
            if r.get("enabled", True) and r.get("threshold") is None:
                unconfigured.append(r["id"])
        routine_ok = rules.get("routine_eligibility", {}).get("configured", False)
        return jsonify({"unconfigured_critical_rules": unconfigured,
                        "routine_eligibility_configured": routine_ok,
                        "clinically_validated": False,
                        "note": "Placeholder rules until official rubric is supplied."})

    @app.errorhandler(404)
    def not_found(_e):
        return jsonify({"error": "not_found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        log_event("error.500", details={"error": str(e)})
        return jsonify({"error": "internal_error"}), 500

    @app.template_filter("prettytime")
    def _prettytime(value):
        if not value:
            return "-"
        try:
            return value.replace("T", " ").replace("Z", " UTC")
        except Exception:
            return str(value)

    from translations import t as _translate, bundle_for

    @app.context_processor
    def inject_language():
        chosen = session.get("lang")
        lang = chosen or "en"
        return {"t": lambda key: _translate(key, lang),
                "current_lang": lang,
                "lang_chosen": bool(chosen),
                "translations_bundle": bundle_for(lang)}

    @app.route("/set-language/<lang>", methods=["GET", "POST"])
    def set_language(lang):
        if lang in ("en", "hi", "te"):
            session["lang"] = lang
        nxt = session.pop("lang_next", None)
        return redirect(nxt or url_for("patient.welcome"))

    @app.route("/change-language")
    def change_language():
        session.pop("lang", None)
        return redirect(url_for("patient.welcome"))

    return app


app = create_app()


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    print("\n  LIFE-LINE AI running on http://" + host + ":" + str(port))
    print("  Demo mode: " + str(Config.DEMO_MODE))
    print("  Staff login: /staff/login\n")
    app.run(host=host, port=port, debug=debug)
