import pytest

from triage_agent.backends.anthropic_backend import AnthropicBackend
from triage_agent.tools import build_default_registry


def test_anthropic_backend_requires_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        AnthropicBackend(build_default_registry())
