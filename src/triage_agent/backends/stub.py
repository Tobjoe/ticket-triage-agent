"""Deterministic, rule-based stub backend.

This lets the whole agent loop, tool dispatch, confidence logic, and eval
run offline with zero network calls and fully reproducible outputs. It is a
genuine (if simple) keyword classifier, not a canned script, so eval numbers
reflect real behaviour of the surrounding machinery.
"""

from __future__ import annotations

from triage_agent.backends.base import BackendTurn, FinalProposal
from triage_agent.schemas import (
    Action,
    Category,
    Classification,
    DraftReply,
    Priority,
    Ticket,
    ToolCall,
    ToolResult,
)

# category -> keyword triggers
_KEYWORDS: dict[Category, tuple[str, ...]] = {
    Category.BILLING: ("bill", "payment", "invoice", "card", "refund", "charge", "subscription"),
    Category.LEGAL: ("legal", "lawsuit", "gdpr", "attorney", "sue", "court", "compliance"),
    Category.ACCOUNT: ("password", "login", "2fa", "account", "team", "invite", "email"),
    Category.TECHNICAL: ("sync", "upload", "error", "bug", "crash", "broken", "fail"),
}

_URGENT = ("urgent", "asap", "immediately", "down", "outage", "cannot access")
_HIGH = ("angry", "frustrated", "lawsuit", "refund", "escalate")


def _classify(text: str) -> tuple[Category, float]:
    lowered = text.lower()
    scores = {
        cat: sum(1 for kw in kws if kw in lowered) for cat, kws in _KEYWORDS.items()
    }
    best = max(scores, key=lambda c: scores[c])
    top = scores[best]
    if top == 0:
        return Category.GENERAL, 0.45
    runner_up = sorted(scores.values(), reverse=True)[1]
    # Confident when there is a clear, unambiguous winner.
    confidence = 0.9 if top >= 2 and top > runner_up else 0.7 if top > runner_up else 0.55
    return best, confidence


def _priority(text: str) -> Priority:
    lowered = text.lower()
    if any(w in lowered for w in _URGENT):
        return Priority.URGENT
    if any(w in lowered for w in _HIGH):
        return Priority.HIGH
    return Priority.MEDIUM


class StubBackend:
    """Rule-based backend used for tests and offline demos."""

    def propose(
        self, ticket: Ticket, history: tuple[ToolResult, ...]
    ) -> BackendTurn:
        if not history:
            return self._first_turn(ticket)
        return self._final_turn(ticket, history)

    def _first_turn(self, ticket: Ticket) -> BackendTurn:
        text = f"{ticket.subject} {ticket.body}"
        calls: list[ToolCall] = [
            ToolCall(name="search_kb", arguments={"query": text}),
        ]
        if ticket.customer_id:
            calls.append(
                ToolCall(
                    name="lookup_customer",
                    arguments={"customer_id": ticket.customer_id},
                )
            )
        return BackendTurn(tool_calls=tuple(calls))

    def _final_turn(
        self, ticket: Ticket, history: tuple[ToolResult, ...]
    ) -> BackendTurn:
        text = f"{ticket.subject} {ticket.body}"
        category, confidence = _classify(text)
        classification = Classification(
            category=category, priority=_priority(text), confidence=confidence
        )
        hits = self._kb_hits(history)
        draft = self._build_draft(hits) if hits else None
        action, reason = self._decide(confidence, draft)
        return BackendTurn(
            proposal=FinalProposal(
                classification=classification,
                action=action,
                reason=reason,
                draft=draft,
            )
        )

    @staticmethod
    def _kb_hits(history: tuple[ToolResult, ...]) -> list[dict]:
        for result in history:
            if result.name == "search_kb" and result.ok and result.content:
                return list(result.content)
        return []

    @staticmethod
    def _build_draft(hits: list[dict]) -> DraftReply:
        top = hits[0]
        text = f"Thanks for reaching out. {top['content']}"
        return DraftReply(text=text, sources=tuple(h["id"] for h in hits))

    @staticmethod
    def _decide(confidence: float, draft: DraftReply | None) -> tuple[Action, str]:
        if draft is None:
            return Action.ESCALATE, "No relevant knowledge base article found."
        if confidence >= 0.85:
            return Action.AUTO_RESOLVE, "High-confidence classification with KB match."
        if confidence >= 0.6:
            return Action.DRAFT_FOR_REVIEW, "Moderate confidence; human review advised."
        return Action.ESCALATE, "Low classification confidence."
