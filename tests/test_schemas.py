import pytest
from pydantic import ValidationError

from triage_agent.schemas import (
    SENSITIVE_CATEGORIES,
    Action,
    AgentDecision,
    Category,
    Classification,
    DraftReply,
    Priority,
    Ticket,
    ToolCall,
    ToolResult,
)


def test_ticket_is_frozen():
    ticket = Ticket(id="t1", subject="hi", body="please help")
    with pytest.raises(ValidationError):
        ticket.subject = "changed"


def test_classification_confidence_bounds():
    Classification(category=Category.ACCOUNT, priority=Priority.LOW, confidence=0.0)
    Classification(category=Category.ACCOUNT, priority=Priority.LOW, confidence=1.0)
    with pytest.raises(ValidationError):
        Classification(category=Category.ACCOUNT, priority=Priority.LOW, confidence=1.5)
    with pytest.raises(ValidationError):
        Classification(category=Category.ACCOUNT, priority=Priority.LOW, confidence=-0.1)


def test_draft_reply_defaults_empty_sources():
    draft = DraftReply(text="hello")
    assert draft.sources == ()


def test_agent_decision_minimal():
    decision = AgentDecision(action=Action.ESCALATE, reason="low confidence")
    assert decision.action is Action.ESCALATE
    assert decision.classification is None


def test_sensitive_categories():
    assert Category.BILLING in SENSITIVE_CATEGORIES
    assert Category.LEGAL in SENSITIVE_CATEGORIES
    assert Category.ACCOUNT not in SENSITIVE_CATEGORIES


def test_tool_call_defaults():
    call = ToolCall(name="search_kb")
    assert call.arguments == {}


def test_tool_result_error_path():
    result = ToolResult(name="x", ok=False, error="boom")
    assert result.ok is False
    assert result.content is None
