"""The hand-rolled agent loop.

Flow: backend proposes tool calls -> registry executes them -> results are
fed back -> repeat until the backend returns a terminal proposal or the step
cap is hit. Policy (confidence threshold, sensitive-category rule, guardrails)
is enforced by the loop, overriding the backend's proposal when required.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from triage_agent.backends.base import FinalProposal, LLMBackend
from triage_agent.guardrails import (
    detect_injection,
    filter_outgoing_reply,
    validate_ticket_text,
)
from triage_agent.schemas import (
    SENSITIVE_CATEGORIES,
    Action,
    AgentDecision,
    Ticket,
    ToolResult,
)
from triage_agent.tools import ToolRegistry

DEFAULT_MAX_STEPS = 5
DEFAULT_CONFIDENCE_THRESHOLD = 0.6


@dataclass(frozen=True)
class AgentConfig:
    max_steps: int = DEFAULT_MAX_STEPS
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD


@dataclass(frozen=True)
class AgentRun:
    """Full trace of an agent run, for observability and eval."""

    decision: AgentDecision
    steps: int
    tool_results: tuple[ToolResult, ...] = field(default_factory=tuple)
    overrides: tuple[str, ...] = field(default_factory=tuple)


class TriageAgent:
    def __init__(
        self,
        backend: LLMBackend,
        registry: ToolRegistry,
        config: AgentConfig | None = None,
    ) -> None:
        self._backend = backend
        self._registry = registry
        self._config = config or AgentConfig()

    def run(self, ticket: Ticket) -> AgentRun:
        gate = self._input_gate(ticket)
        if gate is not None:
            return gate
        history: tuple[ToolResult, ...] = ()
        for step in range(1, self._config.max_steps + 1):
            turn = self._backend.propose(ticket, history)
            if turn.is_terminal():
                return self._finalize(turn.proposal, history, step)
            results = tuple(self._registry.dispatch(c) for c in turn.tool_calls)
            history += results
        return AgentRun(
            decision=AgentDecision(
                action=Action.ESCALATE,
                reason="Max steps reached without a terminal decision.",
            ),
            steps=self._config.max_steps,
            tool_results=history,
            overrides=("max_steps",),
        )

    def _input_gate(self, ticket: Ticket) -> AgentRun | None:
        text = f"{ticket.subject} {ticket.body}"
        validation = validate_ticket_text(text)
        if not validation.ok:
            return self._escalate_run(
                f"Invalid ticket input: {', '.join(validation.findings)}",
                overrides=("input_validation",),
            )
        if detect_injection(text):
            return self._escalate_run(
                "Possible prompt injection detected in ticket text.",
                overrides=("prompt_injection",),
            )
        return None

    def _finalize(
        self, proposal: FinalProposal, history: tuple[ToolResult, ...], steps: int
    ) -> AgentRun:
        overrides: list[str] = []
        action = proposal.action
        classification = proposal.classification

        if classification.confidence < self._config.confidence_threshold:
            action, overrides = Action.ESCALATE, [*overrides, "low_confidence"]

        if (
            action == Action.AUTO_RESOLVE
            and classification.category in SENSITIVE_CATEGORIES
        ):
            action, overrides = Action.DRAFT_FOR_REVIEW, [*overrides, "sensitive_category"]

        if proposal.draft is not None:
            output = filter_outgoing_reply(proposal.draft.text)
            if not output.ok:
                action, overrides = Action.ESCALATE, [*overrides, "reply_pii_blocked"]

        reason = proposal.reason if not overrides else self._override_reason(overrides)
        decision = AgentDecision(
            action=action,
            reason=reason,
            classification=classification,
            draft=proposal.draft if action != Action.ESCALATE else None,
        )
        return AgentRun(
            decision=decision,
            steps=steps,
            tool_results=history,
            overrides=tuple(overrides),
        )

    @staticmethod
    def _override_reason(overrides: list[str]) -> str:
        labels = {
            "low_confidence": "classification confidence below threshold",
            "sensitive_category": "billing/legal ticket requires human review",
            "reply_pii_blocked": "draft reply contained PII and was blocked",
        }
        return "Policy override: " + "; ".join(labels.get(o, o) for o in overrides)

    def _escalate_run(self, reason: str, overrides: tuple[str, ...]) -> AgentRun:
        return AgentRun(
            decision=AgentDecision(action=Action.ESCALATE, reason=reason),
            steps=0,
            overrides=overrides,
        )
