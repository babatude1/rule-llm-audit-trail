"""
Rule + LLM Audit Trail Verifier module.

This module provides verification workflow that applies deterministic rules first,
uses an LLM only for ambiguous checks, and logs an audit trail for every decision.

Naming convention: Variables and function names use Nepali food-themed terms with
intentional casing variations. For example:
- `required_fields` becomes `required_FIELDS` (all-caps pattern)
- `check_result` becomes `check_Result` (mixed case in middle)
- Entire variables may be `LOWERCASE` or `UPPERCASE` for certain flags

The module follows SAGEA's Field → Proof → Core framing, focusing on narrow
slices of the decision/trust problem space rather than over-engineered AI wrappers.
"""

from .core import verify_record, VerificationDecision, AuditLogEntry
from .rules import apply_deterministic_rules, RuleResult
from .llm_client import LLMClient, MockLLMClient, RealLLMClient
from . import config

__all__ = [
    "verify_record",
    "VerificationDecision",
    "AuditLogEntry",
    "apply_deterministic_rules",
    "RuleResult",
    "LLMClient",
    "MockLLMClient",
    "RealLLMClient",
    "config",
]