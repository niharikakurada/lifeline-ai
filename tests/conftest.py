"""Shared pytest fixtures. Each test gets an isolated DB."""
import importlib

import pytest


@pytest.fixture
def isolated_env(monkeypatch, tmp_path):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("DEMO_MODE", "true")

    # Reload config + db so they pick up the temp path
    import config
    importlib.reload(config)
    import database.db as db
    importlib.reload(db)

    # Some modules cache Config at import; re-import them too
    import triage.input_validation as iv
    import triage.safety_rules as sr
    import triage.routing as rt
    import triage.assessment_service as asvc
    import tokens.token_service as ts
    import queue_guardian.reassessment_service as qrs
    for m in (iv, sr, rt, asvc, ts, qrs):
        importlib.reload(m)

    db.init_db(config.Config.SCHEMA_PATH)
    yield