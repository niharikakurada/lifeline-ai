"""SQLite helpers. Parameterized queries only."""
import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from config import Config


def _connect():
    conn = sqlite3.connect(Config.DATABASE_PATH, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def get_conn():
    conn = _connect()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction():
    """BEGIN IMMEDIATE prevents token races."""
    conn = _connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def init_db(schema_path: str = None):
    schema_path = schema_path or Config.SCHEMA_PATH
    sql = Path(schema_path).read_text(encoding="utf-8")
    with get_conn() as conn:
        conn.executescript(sql)


def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def log_event(event_type: str, visit_id: str = None, details: dict = None):
    with transaction() as conn:
        conn.execute(
            "INSERT INTO audit_log (event_type, visit_id, details, created_at) "
            "VALUES (?,?,?,?)",
            (event_type, visit_id, json.dumps(details or {}), now_iso()),
        )