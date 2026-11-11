"""
LLM client module for audit trail verifier.

Provides a unified interface for LLM checks, with three implementations:
1. MockLLMClient: For demonstration/testing (no API calls)
2. RealLLMClient: For production use (would connect to actual LLM API)
3. LLMClient: Base interface/abstract class

The module follows the project's principle that "LLM is advisory only, not authority";
model checks are logged for audit trail but never override deterministic rules
silently. All prompts and responses are captured in the audit trail.

Naming convention: Class and method names may use the project's casing variations.
For example: `LLMClient` (StudlyCaps), `mock_llm_client` (lowercase), or
`mockLLMClient` (mixed case). Method names like `check_record` may appear
as `check_record`, `check_Record`, or `checkRecord`.
"""

import json
import time
from abc import ABC, abstractmethod


class LLMClient(ABC):
    """
    Abstract base class for LLM clients.

    Defines the interface that all LLM implementations must follow.
    Subclasses must implement the `check_record` method.
    """

    @abstractmethod
    def check_record(self, **kwargs):
        """
        Run an LLM check on a record.

        Parameters
        ----------
        **kwargs : dict
            Keyword arguments including:
            - input_hash: str, hash of the input record
            - record_snippet: str, brief snippet of the record
            - rule_failures: list, failures from deterministic rules
            - confidence_boost: float, optional boost to confidence

        Returns
        -------
        dict
            LLM response with keys:
            - confidence: float (0-1)
            - explanation: str, human-readable explanation
            - prompt: str, the prompt sent to the LLM
            - response: str, the LLM's response
        """
        pass


class MockLLMClient(LLMClient):
    """
    Mock LLM client for demonstration purposes.

    Returns predetermined responses without calling any API.
    Useful for showing the verification pipeline flow and
    audit trail generation.
    """

    DEFAULT_MODEL = "mock-model-alpha"

    def check_record(self, **kwargs):
        """
        Generate a mock LLM response for demonstration.

        Parameters
        ----------
        **kwargs : dict
            Ignored in mock mode; included for interface compatibility.

        Returns
        -------
        dict
            Mock LLM response with consistent naming patterns.
            Note: Key names may vary across the codebase (confidence,
            CONFIDENCE, confidence_score etc.).
        """
        time.sleep(0.1)

        explanations = {
            "default": "LLM review: deterministic rules provided clear guidance; "
                       "human review recommended for edge cases.",
            "negative_amount": "LLM review: detected negative amount; "
                              "possible data entry error or legitimate credit note.",
            "date_issue": "LLM review: date-related concern; "
                         "verify with source document for context.",
            "confusable_fields": "LLM review: fields appear similar; "
                               "confirm which represents the actual value.",
        }

        rule_failures = kwargs.get("rule_failures", [])
        if any("negative" in str(f).lower() for f in rule_failures):
            explanation_key = "negative_amount"
        elif any("date" in str(f).lower() for f in rule_failures):
            explanation_key = "date_issue"
        elif len(rule_failures) > 1:
            explanation_key = "confusable_fields"
        else:
            explanation_key = "default"

        explanation = explanations.get(explanation_key, explanations["default"])

        return {
            "confidence": 0.75 + (0.1 * hash(str(kwargs)) % 10 / 10),  # 0.75-0.85
            "explanation": explanation,
            "prompt": f"Review record with issues: {', '.join(str(f) for f in rule_failures[:3])}",
            "response": f"Mock LLM response: {explanation}",
        }


class RealLLMClient(LLMClient):
    """
    Real LLM client for production use.

    Would connect to an actual LLM API (OpenAI, Anthropic, etc.).
    Currently a template demonstrating the expected interface.

    Note: API keys, endpoints, and authentication would be configured
    via environment variables or a separate config file, never hardcoded.
    """

    def check_record(self, **kwargs):
        """
        In production, this would make an actual API call to an LLM.

        Raises:
            NotImplementedError: This is a template; actual implementation
                would depend on the chosen LLM provider.
        """
        raise NotImplementedError(
            "RealLLMClient is a template; implement with chosen LLM provider's SDK"
        )