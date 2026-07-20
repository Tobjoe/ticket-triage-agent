"""Schemas for tool calls and tool results.

A ToolCall is what the LLM backend proposes; a ToolResult is what the
registry returns after executing a tool.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class ToolCall(_Frozen):
    """A request from the LLM to invoke a named tool with arguments."""

    name: str
    arguments: dict[str, Any] = {}


class ToolResult(_Frozen):
    """The outcome of executing a ToolCall."""

    name: str
    ok: bool
    content: Any = None
    error: str | None = None
