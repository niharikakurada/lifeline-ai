"""
Race-safe token generation.
Uses BEGIN IMMEDIATE so two simultaneous registrations cannot get the same number.
"""
from datetime import datetime, timezone
from typing import Dict

from config import Config
from database.db import transaction, now_iso


def _today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d")


def generate_token(visit_id: str, queue_category: str, department: str = None) -> Dict:
    """
    Creates a new token in a single transaction.
    Token format: <PREFIX>-<YYYYMMDD>-<4-digit sequence starting at 0001 per day>.
    """
    prefix = Config.TOKEN_PREFIX
    day = _today_key()

    with transaction() as conn:
        # Compute next sequence for today
        row = conn.execute(
            "SELECT token_number FROM tokens "
            "WHERE token_number LIKE ? "
            "ORDER BY token_id DESC LIMIT 1",
            (f"{prefix}-{day}-%",),
        ).fetchone()

        if row:
            try:
                last_seq = int(row["token_number"].rsplit("-", 1)[-1])
            except (ValueError, IndexError):
                last_seq = 0
        else:
            last_seq = 0

        next_seq = last_seq + 1
        token_number = f"{prefix}-{day}-{next_seq:04d}"

        conn.execute(
            "INSERT INTO tokens (token_number, visit_id, queue_category, department, status, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (token_number, visit_id, queue_category, department, "WAITING", now_iso()),
        )

    return {
        "token_number": token_number,
        "visit_id": visit_id,
        "queue_category": queue_category,
        "department": department,
        "status": "WAITING",
        "created_at": now_iso(),
    }


def get_token_for_visit(visit_id: str):
    from database.db import get_conn
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM tokens WHERE visit_id = ? ORDER BY token_id DESC LIMIT 1",
            (visit_id,),
        ).fetchone()
    return dict(row) if row else None


def list_tokens(status: str = None, limit: int = 200):
    from database.db import get_conn
    with get_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM tokens WHERE status = ? ORDER BY token_id DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tokens ORDER BY token_id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def update_token_status(token_number: str, status: str):
    valid = {"WAITING", "CALLED", "DONE", "CANCELLED"}
    if status not in valid:
        raise ValueError(f"Invalid status: {status}")
    with transaction() as conn:
        conn.execute(
            "UPDATE tokens SET status = ? WHERE token_number = ?",
            (status, token_number),
        )