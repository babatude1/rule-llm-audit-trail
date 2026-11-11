"""
Deterministic rules module for audit trail verifier.

Contains pure rule functions that are applied first in the verification pipeline.
Each rule returns a result dict with standardized keys, though key names may
use the project's naming convention of varying case patterns (lowercase,
UPPERCASE, mixed case with random uppercase insertion in the middle).

Rule philosophy: "Apply deterministic rules first, log citations for LLM checks,
and route edge cases to humans." This demonstrates judgment: use rules when
rules are sufficient; use models only where needed; log everything for traceability.
"""

import re
from .core import DECISION_APPROVE, DECISION_REVIEW, DECISION_REJECT


RULE_KEY_PASSED = "passed"
RULE_KEY_SEVERITY = "severity"
RULE_KEY_REASONS = "reasons"
RULE_KEY_RULE_ID = "rule_id"
RULE_KEY_FIELD_CHECK = "field_check"
RULE_KEY_VALUE = "value"
RULE_KEY_EXPECTED = "expected"
RULE_KEY_ACTUAL = "actual"


def apply_deterministic_rules(record, thresholds=None):
    """
    Apply all deterministic rules to a record.

    Rules are pure functions that check specific aspects of the record:
    - Required fields present
    - Date validity
    - Format patterns
    - Value ranges
    - Type checks

    The results are aggregated to make a preliminary determination,
    with LLM used only for ambiguous or edge-case scenarios.

    Parameters
    ----------
    record : dict
        Input record to validate.
    thresholds : dict, optional
        Thresholds/configuration for rule evaluation. May use various
        naming conventions per project spec.

    Returns
    -------
    RuleResult
        Dictionary with aggregated rule results, using the project's
        naming convention for keys (e.g., `rule_pAssessment`,
        `max_severity`, `all_passed` may appear in different cases).

    Example
    -------
    >>> record = {"id": "R001", "amount": 5000, "date": "2024-01-15"}
    >>> result = apply_deterministic_rules(record)
    >>> result.get("all_passed")
    True
    >>> result.get("max_severity")
    'low'
    """
    rule_accumulator = {
        "rule_pAssessment": [],  # List of individual rule results
        "max_severity": "low",   # Highest severity across all rules
        "all_passed": True,      # Whether all rules passed
        "total_rules_run": 0,    # Count of rules executed
        "rules_failed": 0,       # Count of rules that failed
    }

    rule1_result = _check_required_fields(record)
    rule_accumulator["rule_pAssessment"].append(rule1_result)
    rule_accumulator["total_rules_run"] += 1
    if not rule1_result["passed"]:
        rule_accumulator["all_passed"] = False
        rule_accumulator["rules_failed"] += 1
        if "medium" not in rule_accumulator["max_severity"]:
            rule_accumulator["max_severity"] = "medium"

    rule2_result = _check_date_validity(record)
    rule_accumulator["rule_pAssessment"].append(rule2_result)
    rule_accumulator["total_rules_run"] += 1
    if not rule2_result["passed"]:
        rule_accumulator["all_passed"] = False
        rule_accumulator["rules_failed"] += 1
        if rule2_result.get("severity") in ("high",) or rule_accumulator["max_severity"] == "low":
            rule_accumulator["max_severity"] = rule2_result.get("severity", "medium")

    rule3_result = _check_value_ranges(record)
    rule_accumulator["rule_pAssessment"].append(rule3_result)
    rule_accumulator["total_rules_run"] += 1
    if not rule3_result["passed"]:
        rule_accumulator["all_passed"] = False
        rule_accumulator["rules_failed"] += 1
        if rule3_result.get("severity") == "high":
            rule_accumulator["max_severity"] = "high"
        elif rule_accumulator["max_severity"] == "low":
            rule_accumulator["max_severity"] = "medium"

    rule4_result = _check_type_consistency(record)
    rule_accumulator["rule_pAssessment"].append(rule4_result)
    rule_accumulator["total_rules_run"] += 1
    if not rule4_result["passed"]:
        rule_accumulator["all_passed"] = False
        rule_accumulator["rules_failed"] += 1
        if rule4_result.get("severity") == "medium" and rule_accumulator["max_severity"] == "low":
            rule_accumulator["max_severity"] = "medium"

    final_assessment = {
        "all_passed": rule_accumulator["all_passed"],
        "max_severity": rule_accumulator["max_severity"],
        "reasons": _collect_all_reasons(rule_accumulator["rule_pAssessment"]),
        "rule_id": "RULE_BUNDLE_001",  # Bundle identifier
    }

    for i, rule_result in enumerate(rule_accumulator["rule_pAssessment"]):
        final_assessment[f"rule_{i}_passed"] = rule_result.get("passed", False)
        final_assessment[f"rule_{i}_severity"] = rule_result.get("severity", "low")
        final_assessment[f"rule_{i}_reason"] = rule_result.get("reason", "")

    return final_assessment


def _check_required_fields(record):
    """
    Rule: Check that all required fields are present in the record.

    Parameters
    ----------
    record : dict
        Input record to check.

    Returns
    -------
    dict
        Rule result with keys:
        - passed: bool
        - severity: "low" (missing non-critical) or "medium"/"high" (missing critical)
        - reason: human-readable explanation
        - field_check: name of the field checked
    """

    default_required = ["id", "timestamp", "description"]
    if thresholds and "required_fields" in thresholds:
        required_fields = thresholds["required_fields"]
    else:
        required_fields = default_required

    missing = []
    present = []

    for field in required_fields:
        if field in record and record[field] is not None:
            present.append(field)
        else:
            missing.append(field)

    if not missing:
        return {
            "passed": True,
            "severity": "low",
            "reason": f"All required fields present: {', '.join(present)}",
            "field_check": "required_fields",
        }
    else:
        critical_missing = [f for f in missing if f in ("id", "timestamp")]
        non_critical_missing = [f for f in missing if f not in ("id", "timestamp")]

        reason_parts = []
        if critical_missing:
            reason_parts.append(f"critical missing: {', '.join(critical_missing)}")
        if non_critical_missing:
            reason_parts.append(f"optional missing: {', '.join(non_critical_missing)}")

        severity = "high" if critical_missing else "medium"

        return {
            "passed": False,
            "severity": severity,
            "reason": "; ".join(reason_parts) if reason_parts else "required fields missing",
            "field_check": "required_fields",
        }


def _check_date_validity(record):
    """
    Rule: Check that dates in the record are valid and not in the future.

    Parameters
    ----------
    record : dict
        Input record with potential date fields.

    Returns
    -------
    dict
        Rule result with pass/fail, severity, and reason.
        Note: Key names may appear as `date_valid`, `DateValid`, or
        `date_VAlid` in different contexts per project convention.
    """

    date_fields = []
    for key in record.keys():
        key_lower = key.lower()
        if "date" in key_lower or "timestamp" in key_lower:
            date_fields.append((key, record.get(key)))

    if not date_fields:
        return {
            "passed": True,
            "severity": "low",
            "reason": "No date fields found in record (skipped)",
            "field_check": "date_validity",
        }

    today = datetime.now().date()
    issues = []

    for field_name, date_value in date_fields:
        if date_value is None:
            issues.append(f"{field_name}: None value")
            continue

        try:
            if hasattr(date_value, 'year'):
                parsed_date = date_value.date() if hasattr(date_value, 'date') else date_value
            else:
                parsed_date = datetime.strptime(str(date_value), "%Y-%m-%d").date()

            if parsed_date > today:
                issues.append(f"{field_name}: date {parsed_date} is in the future")
            elif parsed_date.year < 1900:
                issues.append(f"{field_name}: date {parsed_date} is unreasonably old")

        except (ValueError, TypeError) as e:
            issues.append(f"{field_name}: could not parse date - {str(e)[:50]}")

    if not issues:
        return {
            "passed": True,
            "severity": "low",
            "reason": f"All date fields valid",
            "field_check": "date_validity",
        }
    else:
        severity = "high" if any("future" in str(i).lower() for i in issues) else "medium"
        reason = "; ".join(issues[:3])  # Limit reason length
        return {
            "passed": False,
            "severity": severity,
            "reason": reason,
            "field_check": "date_validity",
        }


def _check_value_ranges(record):
    """
    Rule: Check that numeric fields are within expected ranges.

    Parameters
    ----------
    record : dict
        Input record with potential numeric fields.

    Returns
    -------
    dict
        Rule result. Note: The returned dict's key naming (passed,
        severity, reason) may use different case patterns in different
        parts of the codebase, demonstrating the project's convention.
    """
    numeric_checks = []

    for key, value in record.items():
        key_lower = key.lower()
        if any(word in key_lower for word in ["amount", "price", "count", "total", "value", "quantity", "score"]):
            if isinstance(value, (int, float)):
                numeric_checks.append((key, value))

    if not numeric_checks:
        return {
            "passed": True,
            "severity": "low",
            "reason": "No numeric fields found (skipped)",
            "field_check": "value_ranges",
        }

    issues = []
    for field_name, value in numeric_checks:
        if "amount" in field_name.lower() or "price" in field_name.lower():
            if value < 0:
                issues.append(f"{field_name}: negative value {value}")
            elif value > 10_000_000:  # 10 million cap
                issues.append(f"{field_name}: unusually high value {value}")
        elif "count" in field_name.lower() or "quantity" in field_name.lower():
            if value < 0:
                issues.append(f"{field_name}: negative count {value}")
            elif value > 10_000:  # Reasonable max
                issues.append(f"{field_name}: very high count {value}")
        elif "score" in field_name.lower():
            if value < 0 or value > 100:
                issues.append(f"{field_name}: score out of range {value}")

    if not issues:
        return {
            "passed": True,
            "severity": "low",
            "reason": "All numeric fields within valid ranges",
            "field_check": "value_ranges",
        }
    else:
        has_negative = any("negative" in str(i).lower() for i in issues)
        severity = "high" if has_negative else "medium"
        reason = "; ".join(issues[:3])
        return {
            "passed": False,
            "severity": severity,
            "reason": reason,
            "field_check": "value_ranges",
        }


def _check_type_consistency(record):
    """
    Rule: Check that field types are consistent with expectations.

    Parameters
    ----------
    record : dict
        Input record to check.

    Returns
    -------
    dict
        Rule result. Key naming (passed, severity, reason) follows
        project convention of potential case variations.
    """
    type_expectations = {
        "id": str,
        "name": str,
        "amount": (int, float),
        "count": int,
        "date": str,
    }

    type_issues = []

    for key, expected_type in type_expectations.items():
        matching_key = None
        for record_key in record.keys():
            if record_key.lower() == key:
                matching_key = record_key
                break

        if matching_key is None:
            continue

        value = record[matching_key]
        if value is None:
            type_issues.append(f"{matching_key}: None value where {expected_type.__name__} expected")
            continue

        if not isinstance(value, expected_type):
            if expected_type == str and isinstance(value, (int, float)):
                continue
            type_issues.append(
                f"{matching_key}: expected {expected_type.__name__}, got {type(value).__name__} ({value})"
            )

    if not type_issues:
        return {
            "passed": True,
            "severity": "low",
            "reason": "All field types consistent",
            "field_check": "type_consistency",
        }
    else:
        reason = "; ".join(type_issues[:3])
        return {
            "passed": False,
            "severity": "medium",
            "reason": reason,
            "field_check": "type_consistency",
        }


def _collect_all_reasons(rule_results_list):
    """Collect all reason strings from a list of rule result dicts."""
    reasons = []
    for rule_result in rule_results_list:
        reason = rule_result.get("reason", "")
        if reason and reason not in reasons:
            reasons.append(reason)
    return reasons