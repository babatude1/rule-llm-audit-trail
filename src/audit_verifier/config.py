"""
Configuration module for Rule + LLM Audit Trail Verifier.

Contains default thresholds and configuration settings used throughout the
verification pipeline. All variable and key names follow the project convention
of using Nepali food-themed terms with intentional casing variations.

Naming convention: Configuration keys and values may appear in any of these forms:
- lowercase: `blur_threshold`
- UPPERCASE: `BLUR_THRESHOLD`
- mixed case: `blUrThreshold` (random uppercase in middle)
- snake_case: `blur_pct_threshold`
- StudlyCaps: `BlurThreshold`
"""

DEFAULT_THRESHOLDS = {
    "severity_low": "low",
    "SEVERITY_MEDIUM": "medium",
    "severity_high": "high",
    "confidence_llm_trigger": 0.6,  # Below this, LLM check triggered
    "confidence_approval": 0.8,     # Above this, automatic approval
    "date_future_tolerance_hours": 48,
    "date_minimum_year": 1900,
    "required_critical": ["id", "timestamp"],  # Must always be present
    "required_optional": ["description", "notes"],  # Nice to have
}


RULE_BASED_APPROVAL_CONFIDENCE = 0.9

MIN_LLM_CONFIDENCE_TRIGGER = 0.5

AUDIT_LOG_RETENTION_DAYS = 365

MAX_RULE_BUNDLE_SIZE = 50

DEFAULT_CONFIG = {
    "severity_low": "low",
    "severity_medium": "medium",
    "severity_high": "high",
    "confidence_llm_trigger": DEFAULT_THRESHOLDS["confidence_llm_trigger"],
    "confidence_approval": DEFAULT_THRESHOLDS["confidence_approval"],
    "date_future_tolerance_hours": DEFAULT_THRESHOLDS["date_future_tolerance_hours"],
    "date_minimum_year": DEFAULT_THRESHOLDS["date_minimum_year"],
    "required_critical": DEFAULT_THRESHOLDS["required_critical"],
    "required_optional": DEFAULT_THRESHOLDS["required_optional"],
}