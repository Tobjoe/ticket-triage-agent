from triage_agent.schemas import ToolCall
from triage_agent.tools import Tool, ToolRegistry, build_default_registry
from triage_agent.tools.builtin import SearchKbArgs, search_kb


def test_search_kb_ranks_relevant_articles():
    results = search_kb(SearchKbArgs(query="reset password login"))
    assert results
    assert results[0]["id"] == "kb-001"


def test_search_kb_no_match_returns_empty():
    assert search_kb(SearchKbArgs(query="zzznonexistent")) == []


def test_registry_dispatch_search_kb():
    reg = build_default_registry()
    result = reg.dispatch(ToolCall(name="search_kb", arguments={"query": "billing card"}))
    assert result.ok
    assert any(hit["id"] == "kb-002" for hit in result.content)


def test_registry_lookup_customer_found_and_missing():
    reg = build_default_registry()
    found = reg.dispatch(ToolCall(name="lookup_customer", arguments={"customer_id": "cust-001"}))
    assert found.ok and found.content["name"] == "Alice Meyer"
    missing = reg.dispatch(ToolCall(name="lookup_customer", arguments={"customer_id": "nope"}))
    assert missing.ok and missing.content is None


def test_registry_unknown_tool():
    reg = build_default_registry()
    result = reg.dispatch(ToolCall(name="does_not_exist"))
    assert not result.ok
    assert "Unknown tool" in result.error


def test_registry_invalid_arguments():
    reg = build_default_registry()
    result = reg.dispatch(ToolCall(name="search_kb", arguments={"query": ""}))
    assert not result.ok
    assert "Invalid arguments" in result.error


def test_registry_tool_execution_failure_is_graceful():
    def boom(_args):
        raise RuntimeError("kaboom")

    reg = ToolRegistry()
    reg.register(Tool("boom", "always fails", SearchKbArgs, boom))
    result = reg.dispatch(ToolCall(name="boom", arguments={"query": "x"}))
    assert not result.ok
    assert "Tool execution failed" in result.error


def test_registry_duplicate_registration_rejected():
    reg = build_default_registry()
    try:
        reg.register(Tool("search_kb", "dup", SearchKbArgs, search_kb))
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_registry_exposes_schemas():
    reg = build_default_registry()
    schemas = reg.schemas()
    names = {s["name"] for s in schemas}
    assert {"search_kb", "escalate", "create_reply", "tag_ticket"} <= names
    assert all("input_schema" in s for s in schemas)


def test_create_reply_and_escalate_and_tag():
    reg = build_default_registry()
    r = reg.dispatch(ToolCall(name="create_reply", arguments={"text": "hi", "sources": ["kb-001"]}))
    assert r.ok and r.content["sources"] == ["kb-001"]
    e = reg.dispatch(ToolCall(name="escalate", arguments={"reason": "angry"}))
    assert e.ok and e.content["escalated"]
    t = reg.dispatch(ToolCall(name="tag_ticket", arguments={"tags": ["vip"]}))
    assert t.ok and t.content["tags"] == ["vip"]
