"""
MANDATORY safety-rule engine. Runs INDEPENDENTLY of any ML model.
This is the last line of defence and it MUST NOT be overridden by ML.
"""
import json
from pathlib import Path
from typing import Any, Dict, List

from config import Config


class SafetyRuleResult:
    def __init__(self):
        self.triggered: List[Dict[str, Any]] = []
        self.unconfigured: List[str] = []
        self.data_quality: List[str] = []
        self.reasons: List[str] = []

    @property
    def has_emergency(self) -> bool:
        return any(t["level"] == "EMERGENCY" for t in self.triggered)

    @property
    def has_unconfigured_critical(self) -> bool:
        return len(self.unconfigured) > 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "triggered": self.triggered,
            "unconfigured": self.unconfigured,
            "data_quality": self.data_quality,
            "reasons": self.reasons,
            "has_emergency": self.has_emergency,
            "has_unconfigured_critical": self.has_unconfigured_critical,
        }


def load_rules(path: str = None) -> Dict[str, Any]:
    path = path or Config.TRIAGE_RULES_PATH
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _apply_operator(value: float, op: str, threshold: float) -> bool:
    if op == "<":  return value < threshold
    if op == "<=": return value <= threshold
    if op == ">":  return value > threshold
    if op == ">=": return value >= threshold
    if op == "==": return value == threshold
    raise ValueError(f"Unknown operator: {op}")


def evaluate(patient: Dict[str, Any], rules: Dict[str, Any] = None) -> SafetyRuleResult:
    rules = rules or load_rules()
    result = SafetyRuleResult()

    # 1) Critical numeric rules
    for rule in rules.get("critical_rules", []):
        if not rule.get("enabled", True):
            continue
        threshold = rule.get("threshold")
        if threshold is None:
            result.unconfigured.append(
                f"Critical rule '{rule['id']}' is enabled but has no threshold configured."
            )
            continue
        field = rule["field"]
        value = patient.get(field)
        if value is None:
            continue
        try:
            if _apply_operator(float(value), rule["operator"], float(threshold)):
                result.triggered.append({
                    "id": rule["id"],
                    "level": rule.get("level_on_trigger", "EMERGENCY"),
                    "reason": rule["reason"],
                    "field": field,
                    "value": value,
                    "threshold": threshold,
                    "unit": rule.get("unit", ""),
                })
                result.reasons.append(rule["reason"])
        except (TypeError, ValueError):
            continue

    # 2) Keyword rules — search complaint + history + medications
    haystack = " ".join([
        str(patient.get("main_complaint", "")),
        str(patient.get("medical_history", "")),
        str(patient.get("medications", "")),
    ]).lower()

    for rule in rules.get("keyword_rules", []):
        if not rule.get("enabled", True):
            continue
        for kw in rule.get("keywords", []):
            if kw.lower() in haystack:
                result.triggered.append({
                    "id": rule["id"],
                    "level": rule.get("level_on_trigger", "EMERGENCY"),
                    "reason": rule["reason"],
                    "matched_keyword": kw,
                })
                result.reasons.append(rule["reason"])
                break

    # 3) Data-quality pass-through
    result.data_quality = list(patient.get("_data_quality_flags", []))

    # 4) Routine eligibility check
    routine_cfg = rules.get("routine_eligibility", {})
    if not routine_cfg.get("configured", False):
        result.unconfigured.append(
            "Routine-eligibility configuration is missing or unconfigured. "
            "No case may be routed to routine OPD until this is provided by the organizers."
        )

    return result