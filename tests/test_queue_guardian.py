def test_reassessment_triggers_alert_when_worse(isolated_env):
    from database.db import transaction, get_conn
    from queue_guardian import reassessment_service

    with transaction() as conn:
        conn.execute(
            "INSERT INTO visits (visit_id, created_at, route) VALUES (?,?,?)",
            ("VQG", "2026-01-01T00:00:00Z", "ROUTINE"),
        )

    result = reassessment_service.submit_reassessment("VQG", {
        "reported_change": "Getting worse",
        "new_symptoms": "cannot breathe",
        "severity": "worse",
    })
    assert result["immediate_alert"] is True

    with get_conn() as conn:
        alerts = conn.execute("SELECT * FROM alerts WHERE visit_id = ?", ("VQG",)).fetchall()
    assert len(alerts) >= 1


def test_reassessment_without_concerning_text_does_not_alert(isolated_env):
    from database.db import transaction, get_conn
    from queue_guardian import reassessment_service

    with transaction() as conn:
        conn.execute(
            "INSERT INTO visits (visit_id, created_at, route) VALUES (?,?,?)",
            ("VQG2", "2026-01-01T00:00:00Z", "ROUTINE"),
        )

    result = reassessment_service.submit_reassessment("VQG2", {
        "reported_change": "Feeling about the same",
        "new_symptoms": "",
        "severity": "same",
    })
    assert result["immediate_alert"] is False

    with get_conn() as conn:
        alerts = conn.execute("SELECT * FROM alerts WHERE visit_id = ?", ("VQG2",)).fetchall()
    assert len(alerts) == 0