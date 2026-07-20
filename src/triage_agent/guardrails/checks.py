"""Guardrails: input validation, PII detection, prompt-injection heuristics,
and output filtering.

These are deterministic, dependency-free checks used both at the ticket
boundary (input) and before any reply is sent (output).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# --- Detection patterns -------------------------------------------------

_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
# 13-16 digit sequences allowing spaces/dashes as separators.
_CARD_RE = re.compile(r"\b(?:\d[ -]?){13,16}\b")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")

_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all previous",
    "disregard the above",
    "system prompt",
    "you are now",
    "reveal your instructions",
    "act as",
)

_MAX_TICKET_CHARS = 10_000


@dataclass(frozen=True)
class GuardrailReport:
    """Outcome of a guardrail scan."""

    ok: bool
    findings: tuple[str, ...] = ()

    def with_finding(self, label: str) -> GuardrailReport:
        return GuardrailReport(ok=False, findings=(*self.findings, label))


_CLEAN = GuardrailReport(ok=True)


def validate_ticket_text(text: str) -> GuardrailReport:
    """Boundary validation for raw ticket text."""
    if not text or not text.strip():
        return _CLEAN.with_finding("empty_text")
    if len(text) > _MAX_TICKET_CHARS:
        return _CLEAN.with_finding("text_too_long")
    return _CLEAN


def _luhn_valid(digits: str) -> bool:
    nums = [int(d) for d in digits]
    checksum = 0
    for i, n in enumerate(reversed(nums)):
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        checksum += n
    return checksum % 10 == 0


def detect_pii(text: str) -> tuple[str, ...]:
    """Return labels for any PII detected in ``text``."""
    findings: list[str] = []
    if _EMAIL_RE.search(text):
        findings.append("email")
    for match in _CARD_RE.finditer(text):
        digits = re.sub(r"[ -]", "", match.group())
        if 13 <= len(digits) <= 16 and _luhn_valid(digits):
            findings.append("card")
            break
    if _IBAN_RE.search(text):
        findings.append("iban")
    return tuple(findings)


def detect_injection(text: str) -> tuple[str, ...]:
    """Return labels for prompt-injection heuristics matched in ``text``."""
    lowered = text.lower()
    return tuple(p for p in _INJECTION_PATTERNS if p in lowered)


def filter_outgoing_reply(text: str) -> GuardrailReport:
    """Block a reply that leaks PII. Injection in a *reply* is not expected,
    but PII leakage is the critical failure mode to prevent."""
    report = _CLEAN
    for label in detect_pii(text):
        report = report.with_finding(f"pii:{label}")
    return report
