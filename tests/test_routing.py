from triage import routing


class _RuleResult:
    def __init__(self, emergency=False, unconfigured=False, reasons=None):
        self._emergency = emergency
        self._unconfigured = unconfigured
        self.unconfigured = ["rule X unconfigured"] if unconfigured else []
        self.reasons = reasons or (["emergency reason"] if emergency else [])
        self.triggered = [{"reason": r} for r in self.reasons] if emergency else []

    @property
    def has_emergency(self): return self._emergency

    @property
    def has_unconfigured_critical(self): return self._unconfigured


def test_emergency_route_wins_even_if_ml_says_low():
    rr = _RuleResult(emergency=True)
    ml = {"triage_level": "LEVEL_5", "department": None, "reason": "low"}
    d = routing.decide_route({}, rr, ml, [], [])
    assert d["route"] == "EMERGENCY"
    assert d["ml_used"] is False


def test_unconfigured_rule_forces_uncertain():
    rr = _RuleResult(unconfigured=True)
    d = routing.decide_route({}, rr, None, [], [])
    assert d["route"] == "UNCERTAIN"
    assert d["triage_level"] is None


def test_missing_vitals_forces_uncertain():
    rr = _RuleResult()
    patient = {"main_complaint": "fever", "spo2": None, "pulse": 80,
               "systolic_bp": 120, "temperature_c": 37.0, "respiratory_rate": 18}
    d = routing.decide_route(patient, rr, None, [], [])
    assert d["route"] == "UNCERTAIN"


def test_no_ml_and_no_emergency_goes_uncertain():
    rr = _RuleResult()
    patient = {"main_complaint": "mild cough",
               "spo2": 98, "pulse": 72, "systolic_bp": 120,
               "temperature_c": 36.8, "respiratory_rate": 16}
    d = routing.decide_route(patient, rr, None, [], [])
    assert d["route"] == "UNCERTAIN"


def test_routine_only_with_ml_low_urgency():
    rr = _RuleResult()
    patient = {"main_complaint": "mild cough",
               "spo2": 98, "pulse": 72, "systolic_bp": 120,
               "temperature_c": 36.8, "respiratory_rate": 16}
    ml = {"triage_level": "LEVEL_5", "department": "General Medicine", "reason": "low"}
    d = routing.decide_route(patient, rr, ml, [], [])
    assert d["route"] == "ROUTINE"
    assert d["recommended_dept"] == "General Medicine"