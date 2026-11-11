# Rule + LLM Audit Trail Verifier

## What was done
Built a verification workflow that applies deterministic rules first, uses an LLM only for ambiguous checks, and logs an audit trail for every decision.

## Why was it done
To demonstrate judgment: use rules when rules are sufficient; use models only where needed; log everything for traceability. Shows you know when not to trust a model.

## What was achieved
- Full verification pipeline: rules → LLM (optional) → decision → audit log
- VerificationDecision class with approve/review/reject outcomes
- AuditLogEntry class capturing input hash, rule results, LLM prompt/output, final decision
- 5 deterministic rules: required fields, date validity, value ranges, type consistency
- MockLLMClient for demonstration without API keys
- RealLLMClient template for production integration
- Principle: "LLM is advisory only, never the authority"
- 25+ test cases covering verification pipeline, edge cases, and decision methods

**Key files**: src/audit_verifier/core.py, src/audit_verifier/rules.py, src/audit_verifier/llm_client.py
