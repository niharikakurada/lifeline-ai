from triage import input_validation


def test_missing_age_flagged_not_defaulted():
    clean, flags, errors = input_validation.validate_patient({"patient_name": "A"})
    assert clean["patient_age"] is None
    assert any("Age" in f for f in flags)


def test_age_out_of_range_rejected():
    clean, flags, _ = input_validation.validate_patient({"patient_age": 200})
    assert clean["patient_age"] is None
    assert any("plausible" in f for f in flags)


def test_vital_out_of_sanity_bounds_rejected():
    clean, flags, _ = input_validation.validate_patient({"spo2": 20})
    assert clean["spo2"] is None
    assert any("Oxygen saturation" in f for f in flags)


def test_non_numeric_vital_rejected():
    clean, flags, _ = input_validation.validate_patient({"pulse": "abc"})
    assert clean["pulse"] is None
    assert any("not numeric" in f for f in flags)


def test_systolic_not_greater_than_diastolic_both_rejected():
    clean, flags, _ = input_validation.validate_patient(
        {"systolic_bp": 80, "diastolic_bp": 100}
    )
    assert clean["systolic_bp"] is None
    assert clean["diastolic_bp"] is None
    assert any("Systolic BP is not greater" in f for f in flags)


def test_blank_is_not_treated_as_normal():
    clean, flags, _ = input_validation.validate_patient({})
    for f in ("systolic_bp", "pulse", "temperature_c", "spo2", "respiratory_rate"):
        assert clean[f] is None