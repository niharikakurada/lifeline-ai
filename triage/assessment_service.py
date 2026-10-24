"""
Combines: validation -> safety rules -> optional ML -> routing decision.
Conservative combination logic:
  - EMERGENCY if any emergency safety rule fires.
  - UNCERTAIN if:
        * any critical rule is unconfigured, OR
        * routine eligibility is unconfigured, OR
        * validation produced severe data-quality issues, OR
        * ML model is unavailable and no emergency rule fired.
  - ROUTINE only if ALL conditions are explicitly satisfied AND
    routine eligibility is configured.
"""
from typing import Any, Dict, Optional

from triage import input_validation, safety_rules
from triage.routing import decide_route


def assess(payload: Dict[str, Any],
           model_service: Optional[Any] = None) -> Dict[str, Any]:
    clean, flags, hard_errors = input_validation.validate_patient(payload)

    rule_result = safety_rules.evaluate(clean)

    ml_result = None
    if model_service is not None and model_service.is_available():
        try:
            ml_result = model_service.predict(clean)
        except Exception as exc:
            flags.append(f"ML model error ({exc.__class__.__name__}); ML result ignored.")
            ml_result = None

    decision = decide_route(
        patient=clean,
        rule_result=rule_result,
        ml_result=ml_result,
        data_quality_flags=flags,
        hard_errors=hard_errors,
    )
    return decision