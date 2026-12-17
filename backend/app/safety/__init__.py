"""Deterministic scam safety rules (R1-R6) and STOP templates. No LLM, ever (invariants 1, 3, 8)."""

from app.safety.rules import (
    CompiledKeywords,
    SafetyInput,
    SafetyResult,
    big_amount_limit,
    check,
    compile_keywords,
    evaluate,
    message_rules,
    payee_key,
)
from app.safety.templates import (
    alert_text,
    approval_text,
    decision_text,
    format_inr,
    own_safety_chips,
    rule_chips,
    stop_line,
)

__all__ = [
    "CompiledKeywords",
    "SafetyInput",
    "SafetyResult",
    "alert_text",
    "approval_text",
    "big_amount_limit",
    "check",
    "compile_keywords",
    "decision_text",
    "evaluate",
    "format_inr",
    "message_rules",
    "own_safety_chips",
    "payee_key",
    "rule_chips",
    "stop_line",
]
