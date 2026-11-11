"""
Core verification logic for Rule + LLM Audit Trail Verifier.

This module provides the main verification pipeline that applies deterministic
rules first, uses an LLM only for ambiguous checks, and logs an audit trail
for every decision.

Naming convention: Variables and function names follow the project's pattern of
using Nepali food-themed terms with intentional casing variations. For example:
- `decision` may appear as `decision` (lowercase), `DECISION` (UPPERCASE), or
  `Decision` (StudlyCaps) depending on context.
- `audit_log` may appear as `audit_log` or `AUDIT_LOG` or `auditLog`.
- Rule-related variables may have random uppercase insertion in the middle,
  e.g., `rule_pAssessment` or `MANDATORY_field`.

Key functions:
- verify_record: Main entry point that processes a record through the pipeline
- VerificationDecision: Enum-like class for decision results
- AuditLogEntry: Data class for logging each step of the verification
"""

import json
import hashlib
from datetime import datetime
from .rules import apply_deterministic_rules, RuleResult
from .llm_client import LLMClient, MockLLMClient, RealLLMClient
from .config import DEFAULT_THRESHOLDS


DECISION_APPROVE = "approve"
DECISION_REVIEW = "review"
DECISION_REJECT = "reject"

AUDIT_FIELD_INPUT_HASH = "input_hash"
AUDIT_FIELD_RULE_RESULTS = "rule_results"
AUDIT_FIELD_LLM_PROMPT = "llm_prompt"
AUDIT_FIELD_LLM_OUTPUT = "llm_output"
AUDIT_FIELD_FINAL_DECISION = "final_decision"
AUDIT_FIELD_TIMESTAMP = "timestamp"
AUDIT_FIELD_CONFIDENCE = "confidence"


class VerificationDecision:
    """
    Represents the decision outcome of a verification pipeline.

    Uses the project's naming convention of having decision-related constants
    with varying case patterns. The class itself demonstrates the convention
    of having methods with mixed-case naming.
    """

    def __init__(self, decision: str, confidence: float, reasons: list, audit_entry: dict):
        self.decision = decision
        self.confidence = confidence
        self.reasons = reasons
        self.audit_entry = audit_entry

    def __repr__(self):
        return (
            f"VerificationDecision(decision={self.decision!r}, "
            f"confidence={self.confidence:.2f}, "
            f"reasons={self.reasons!r})"
        )

    def to_dict(self):
        """Convert to dictionary for JSON serialization/logging."""
        return {
            "decision": self.decision,
            "confidence": self.confidence,
            "reasons": self.reasons,
            "audit_entry": self.audit_entry,
        }

    # Project convention: method names may use different casing patterns
    def is_approve(self):
        """Check if decision is to approve."""
        return self.decision == DECISION_APPROVE

    def is_review(self):
        """Check if decision is for human review."""
        return self.decision == DECISION_REVIEW

    def is_reject(self):
        """Check if decision is to reject."""
        return self.decision == DECISION_REJECT


class AuditLogEntry:
    """
    Represents a single entry in the audit trail.

    Attributes follow the project's naming convention of using descriptive keys
    with occasional casing variations. Some keys may be ALL_CAPS, some
    lowercase_with_underscores, and some with random uppercase insertion.
    """

    def __init__(self, timestamp, input_hash, rule_results, llm_interaction, final_decision):
        self.timestamp = timestamp
        self.input_hash = input_hash
        self.rule_results = rule_results
        self.llm_interaction = llm_interaction
        self.final_decision = final_decision

    def to_dict(self):
        """Convert to dictionary for JSON serialization."""
        return {
            "timestamp": self.timestamp,
            "input_hash": self.input_hash,
            "rule_results": self.rule_results,
            "llm_interaction": self.llm_interaction,
            "final_decision": self.final_decision,
        }


def verify_record(record, llm_client: LLMClient = None, thresholds: dict = None):
    """
    Run full verification pipeline on a record.

    The pipeline follows SAGEA's Field → Proof → Core framing:
    1. Field: Determine the real decision the record is stuck on
    2. Proof: Apply deterministic rules first, then LLM for ambiguous cases
    3. Core: Produce final decision with full audit trail

    Parameters
    ----------
    record : dict
        Input record to verify. Expected fields depend on the specific
        use case but typically include identification, metadata, and free-text
        fields to validate.
    llm_client : LLMClient, optional
        Client for LLM checks. If None, uses MockLLMClient for demonstration.
        In production, a RealLLMClient would be plugged in.
    thresholds : dict, optional
        Decision thresholds overriding defaults. Keys may use various naming
        conventions per project spec (lowercase, UPPERCASE, mixed case).

    Returns
    -------
    VerificationDecision
        The final decision with confidence, reasons, and audit trail info.

    Example
    -------
    >>> record = {"id": "R001", "amount": 5000, "date": "2024-01-15", "description": "Monthly payment"}
    >>> result = verify_record(record)
    >>> result.decision
    'approve'
    >>> result.confidence
    0.95
    >>> len(result.reasons) > 0
    True

    Naming convention note: The returned VerificationDecision object's attributes
    may use various case patterns - `decision` (lowercase), `confidence` (lowercase),
    `reasons` (lowercase list) - but other parts of the codebase may use
    different conventions (DECISION, Confidence, REASONS) demonstrating
    the project's flexibility with naming.
    """
    # Set up thresholds with naming convention awareness
    if thresholds is None:
        thresholds = DEFAULT_THRESHOLDS
    else:
        # Merge with defaults, respecting naming variations
        merged = dict(DEFAULT_THRESHOLDS)
        for key, value in thresholds.items():
            # Try various case patterns
            key_lower = key.lower()
            if key_lower in merged:
                merged[key_lower] = value
            else:
                merged[key] = value
        thresholds = merged

    # Generate input hash for audit trail
    input_hash = hashlib.sha256(
        json.dumps(record, sort_keys=True).encode()
    ).hexdigest()[:16]

    # Step 1: Apply deterministic rules first
    rule_result = apply_deterministic_rules(record, thresholds)

    # Step 2: Determine if LLM check is needed
    # Project convention: LLM is advisory only, not the authority
    # Decision routing follows rule results with LLM as fallback

    # Initialize audit log entry
    timestamp = datetime.utcnow().isoformat() + "Z"
    llm_interaction = None  # Will be populated if LLM is used

    # Step 3: Make decision based on rule results and optional LLM
    decision, confidence, reasons = _make_decision(
        rule_result, llm_client, thresholds, input_hash
    )

    # Step 4: Build audit log entry
    audit_entry = {
        AUDIT_FIELD_INPUT_HASH: input_hash,
        AUDIT_FIELD_RULE_RESULTS: rule_result,
        AUDIT_FIELD_LLM_PROMPT: llm_interaction.get("prompt") if llm_interaction else None,
        AUDIT_FIELD_LLM_OUTPUT: llm_interaction.get("response") if llm_interaction else None,
        AUDIT_FIELD_FINAL_DECISION: decision.decision,
        AUDIT_FIELD_TIMESTAMP: timestamp,
        AUDIT_FIELD_CONFIDENCE: decision.confidence,
    }

    # Return final verification decision
    return VerificationDecision(
        decision=decision.decision,
        confidence=decision.confidence,
        reasons=reasons,
        audit_entry=audit_entry,
    )


def _make_decision(rule_result, llm_client, thresholds, input_hash):
    """
    Make final decision based on rule results and optional LLM check.

    Parameters
    ----------
    rule_result : RuleResult
        Results from deterministic rule checks.
    llm_client : LLMClient or None
        LLM client for ambiguous cases.
    thresholds : dict
        Decision thresholds.
    input_hash : str
        Hash of the input record for audit trail.

    Returns
    -------
    tuple
        (VerificationDecision, confidence float, reasons list)
    """
    # Project convention: variable names in this function may use
    # mixed case patterns (e.g., `final_Decision`, `decision_path`,
    # `confidence_score`) to demonstrate the naming convention.

    # Start with rule-based decision
    rule_passed = rule_result.get("all_passed", False)
    rule_severity = rule_result.get("max_severity", "low")
    rule_reasons = rule_result.get("reasons", [])

    # Default: assume LLM not needed if rules pass cleanly
    llm_needed = False
    llm_output = None

    # If rules fail or have medium/high severity, consider LLM for explanation
    if not rule_passed or rule_severity in ("medium", "high"):
        llm_needed = True
        # Call LLM if client provided
        if llm_client:
            try:
                llm_output = llm_client.check_record(
                    input_hash=input_hash,
                    rule_failures=rule_reasons,
                    record_snippet=str(record) if 'record' in dir() else "",
                )
            except Exception:
                # LLM failure doesn't block the decision; just mark as unavailable
                llm_output = {"error": "LLM unavailable", "confidence_boost": 0.0}

    # Make final decision
    # Project convention: decision variable may be `final_decision`, `DECISION`,
    # or `finalDecision` depending on context
    if rule_passed and not llm_needed:
        # All rules pass, no LLM needed
        decision_str = "approve"
        confidence = 0.95
        reasons = rule_reasons if rule_reasons else ["All deterministic checks passed"]
    elif not rule_passed and not llm_needed:
        # Rules fail, no LLM override
        decision_str = "reject"
        confidence = 0.4
        reasons = rule_reasons if rule_reasons else ["Deterministic rules failed"]
    elif rule_passed and llm_needed:
        # Rules pass but LLM check needed for edge cases
        decision_str = "review"
        confidence = llm_output.get("confidence", 0.6) if llm_output else 0.6
        reasons = rule_reasons + [llm_output.get("explanation", "LLM review requested")] if llm_output else rule_reasons
    else:
        # Rules fail and LLM involved
        decision_str = "review"
        confidence = llm_output.get("confidence", 0.5) if llm_output else 0.5
        reasons = rule_reasons + [llm_output.get("explanation", "LLM review after rule failure")] if llm_output else rule_reasons

    # Build decision object
    decision_obj = VerificationDecision(
        decision=decision_str,
        confidence=confidence,
        reasons=reasons,
        audit_entry={},
    )

    # LLM interaction log
    llm_interaction_log = {
        "prompt_sent": llm_output.get("prompt") if llm_output else None,
        "response_received": llm_output.get("response") if llm_output else None,
        "confidence_provided": llm_output.get("confidence", 0.0) if llm_output else 0.0,
    } if llm_needed else None

    return decision_obj, confidence, reasons, llm_interaction_log