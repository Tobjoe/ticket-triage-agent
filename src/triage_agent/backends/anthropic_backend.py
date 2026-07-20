"""Real Anthropic backend.

This is intentionally not exercised in tests (no ANTHROPIC_API_KEY, no
network). It documents how the same ``LLMBackend`` interface maps onto the
Anthropic tool-use API. The import of ``anthropic`` is guarded so the rest
of the package works without the SDK's runtime configuration.
"""

from __future__ import annotations

import json
import os

from triage_agent.backends.base import BackendTurn, FinalProposal
from triage_agent.schemas import Classification, DraftReply, Ticket, ToolCall, ToolResult
from triage_agent.tools import ToolRegistry

_SYSTEM_PROMPT = (
    "You are a support triage agent. Classify the ticket, use tools to "
    "gather knowledge, and either draft a reply or escalate. When unsure, "
    "escalate. Never auto-resolve billing or legal tickets."
)

_MODEL = "claude-3-5-sonnet-latest"


class AnthropicBackend:
    """Adapts the Anthropic Messages API to the ``LLMBackend`` protocol.

    Instantiation fails fast if the SDK or API key is unavailable, so misuse
    surfaces immediately rather than mid-loop.
    """

    def __init__(self, registry: ToolRegistry, model: str = _MODEL) -> None:
        try:
            import anthropic  # noqa: F401
        except ImportError as exc:  # pragma: no cover - env-dependent
            raise RuntimeError("anthropic SDK not installed") from exc
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        from anthropic import Anthropic

        self._client = Anthropic()
        self._registry = registry
        self._model = model

    def propose(  # pragma: no cover - requires network + credentials
        self, ticket: Ticket, history: tuple[ToolResult, ...]
    ) -> BackendTurn:
        messages = self._build_messages(ticket, history)
        response = self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            system=_SYSTEM_PROMPT,
            tools=self._registry.schemas(),
            messages=messages,
        )
        return self._parse(response)

    def _build_messages(  # pragma: no cover
        self, ticket: Ticket, history: tuple[ToolResult, ...]
    ) -> list[dict]:
        content = f"Subject: {ticket.subject}\n\n{ticket.body}"
        if history:
            content += "\n\nTool results:\n" + json.dumps(
                [{"name": r.name, "ok": r.ok, "content": r.content} for r in history],
                default=str,
            )
        return [{"role": "user", "content": content}]

    @staticmethod
    def _parse(response) -> BackendTurn:  # pragma: no cover
        tool_calls: list[ToolCall] = []
        for block in response.content:
            if getattr(block, "type", None) == "tool_use":
                tool_calls.append(ToolCall(name=block.name, arguments=block.input))
        if tool_calls:
            return BackendTurn(tool_calls=tuple(tool_calls))
        # Expect a JSON proposal in the text block when no tools are called.
        text = "".join(b.text for b in response.content if getattr(b, "type", None) == "text")
        payload = json.loads(text)
        draft = payload.get("draft")
        return BackendTurn(
            proposal=FinalProposal(
                classification=Classification(**payload["classification"]),
                action=payload["action"],
                reason=payload["reason"],
                draft=DraftReply(**draft) if draft else None,
            )
        )
