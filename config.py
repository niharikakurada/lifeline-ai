"""Central configuration. Reads from environment variables."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    STAFF_USERNAME = os.environ.get("STAFF_USERNAME", "nurse")
    STAFF_PASSWORD = os.environ.get("STAFF_PASSWORD", "changeme")
    DEMO_MODE = os.environ.get("DEMO_MODE", "true").lower() == "true"
    TOKEN_PREFIX = os.environ.get("TOKEN_PREFIX", "OPD")
    HOSPITAL_NAME = os.environ.get(
        "HOSPITAL_NAME", "Government General Hospital (DEMO)"
    )

    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH", str(BASE_DIR / "life_line.db")
    )
    SCHEMA_PATH = str(BASE_DIR / "database" / "schema.sql")

    TRIAGE_RULES_PATH = os.environ.get(
        "TRIAGE_RULES_PATH", str(BASE_DIR / "config" / "triage_rules.json")
    )
    DEPARTMENT_MAPPING_PATH = os.environ.get(
        "DEPARTMENT_MAPPING_PATH",
        str(BASE_DIR / "config" / "department_mapping.json"),
    )

    ML_MODEL_DIR = os.environ.get(
        "ML_MODEL_DIR", str(BASE_DIR / "ml" / "models")
    )
    ML_MODEL_PATH = os.path.join(ML_MODEL_DIR, "triage_model.joblib")