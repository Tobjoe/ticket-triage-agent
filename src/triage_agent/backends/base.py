"""LLM backend abstraction.

A backend turns the current ticket + tool-result history into a
``BackendTurn``: either a batch of tool calls to execute, or a terminal
``FinalProposal``. The agent loop, not the backend, enforces confidence
thresholds and guardrails.
"""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict

from triage_agent.schemas import (
    Action,
    Classification,
    DraftReply,
    Ticket,
    ToolCall,
    ToolResult,
)


class FinalProposal(BaseModel):
    """A backend's proposed terminal outcome (subject to policy overrides)."""

    model_config = ConfigDict(frozen=True)

    classification: Classification
    action: Action
    reason: str
    draft: DraftReply | None = None


class BackendTurn(BaseModel):
    """One backend step: run tools, or finish."""

    model_config = ConfigDict(frozen=True)

    tool_calls: tuple[ToolCall, ...] = ()
    proposal: FinalProposal | None = None

    def is_terminal(self) -> bool:
        return self.proposal is not None


class LLMBackend(Protocol):
    """Interface implemented by the stub and the real Anthropic backend."""

    def propose(
        self, ticket: Ticket, history: tuple[ToolResult, ...]
    ) -> BackendTurn: ...
