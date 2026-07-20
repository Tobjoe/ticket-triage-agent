"""Core domain schemas for the triage agent.

All models are immutable (frozen) Pydantic v2 models. They define the
structured output contract between the LLM backend, the agent loop, and
the tools.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Category(str, Enum):
    """Support ticket category. Some categories are policy-sensitive."""

    ACCOUNT = "account"
    BILLING = "billing"
    TECHNICAL = "technical"
    LEGAL = "legal"
    GENERAL = "general"


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class Action(str, Enum):
    """Terminal decision the agent can take for a ticket."""

    AUTO_RESOLVE = "auto_resolve"
    DRAFT_FOR_REVIEW = "draft_for_review"
    ESCALATE = "escalate"


# Categories that must never be auto-resolved by the agent.
SENSITIVE_CATEGORIES: frozenset[Category] = frozenset(
    {Category.BILLING, Category.LEGAL}
)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Ticket(_Frozen):
    """An incoming support ticket."""

    id: str
    subject: str
    body: str
    customer_id: str | None = None


class Classification(_Frozen):
    """Structured classification result for a ticket."""

    category: Category
    priority: Priority
    confidence: float = Field(ge=0.0, le=1.0)


class DraftReply(_Frozen):
    """A drafted reply, optionally grounded in KB article ids."""

    text: str
    sources: tuple[str, ...] = ()


class AgentDecision(_Frozen):
    """The terminal decision produced by the agent loop."""

    action: Action
    reason: str
    classification: Classification | None = None
    draft: DraftReply | None = None
