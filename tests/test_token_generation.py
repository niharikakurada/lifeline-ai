from concurrent.futures import ThreadPoolExecutor


def test_tokens_are_unique(isolated_env):
    from database.db import transaction
    from tokens import token_service

    for vid in ("V1", "V2"):
        with transaction() as conn:
            conn.execute(
                "INSERT INTO visits (visit_id, created_at, route) VALUES (?,?,?)",
                (vid, "2026-01-01T00:00:00Z", "ROUTINE"),
            )

    t1 = token_service.generate_token("V1", "OPD")
    t2 = token_service.generate_token("V2", "OPD")
    assert t1["token_number"] != t2["token_number"]


def test_concurrent_token_generation_is_race_safe(isolated_env):
    from database.db import transaction
    from tokens import token_service

    for i in range(20):
        with transaction() as conn:
            conn.execute(
                "INSERT INTO visits (visit_id, created_at, route) VALUES (?,?,?)",
                (f"V{i}", "2026-01-01T00:00:00Z", "ROUTINE"),
            )

    results = []

    def worker(i):
        results.append(token_service.generate_token(f"V{i}", "OPD")["token_number"])

    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(worker, range(20)))

    assert len(set(results)) == 20, f"Duplicate token numbers: {results}"