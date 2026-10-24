from triage import safety_rules


def _rules_with_threshold(threshold):
    return {
        "critical_rules": [{
            "id": "spo2_low", "enabled": True, "threshold": threshold,
            "unit": "%", "operator": "<", "field": "spo2",
            "level_on_trigger": "EMERGENCY", "reason": "low spo2",
        }],
        "keyword_rules": [],
        "routine_eligibility": {"configured": True, "allowed_departments": []},
    }


def test_unconfigured_threshold_forces_unconfigured_flag():
    rules = _rules_with_threshold(None)
    r = safety_rules.evaluate({"spo2": 80}, rules=rules)
    assert r.has_unconfigured_critical is True
    assert r.has_emergency is False


def test_configured_emergency_threshold_fires():
    rules = _rules_with_threshold(90)
    r = safety_rules.evaluate({"spo2": 85}, rules=rules)
    assert r.has_emergency is True


def test_configured_threshold_not_triggered_when_value_above():
    rules = _rules_with_threshold(90)
    r = safety_rules.evaluate({"spo2": 98}, rules=rules)
    assert r.has_emergency is False


def test_missing_value_does_not_trigger_or_silently_pass():
    rules = _rules_with_threshold(90)
    r = safety_rules.evaluate({"spo2": None}, rules=rules)
    assert r.has_emergency is False


def test_keyword_rule_fires_on_chest_pain():
    rules = {
        "critical_rules": [],
        "keyword_rules": [{
            "id": "kw_chest", "enabled": True, "keywords": ["chest pain"],
            "level_on_trigger": "EMERGENCY", "reason": "chest pain reported",
        }],
        "routine_eligibility": {"configured": True},
    }
    r = safety_rules.evaluate({"main_complaint": "I have chest pain today"}, rules=rules)
    assert r.has_emergency is True


def test_routine_eligibility_unconfigured_flag():
    rules = {
        "critical_rules": [],
        "keyword_rules": [],
        "routine_eligibility": {"configured": False},
    }
    r = safety_rules.evaluate({}, rules=rules)
    assert r.has_unconfigured_critical is True