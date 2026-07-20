"""Tool registry: dispatches named tool calls, validates arguments against a
Pydantic schema, and returns structured ToolResult objects.

Each tool declares a Pydantic argument model. The registry validates the
LLM-proposed arguments against it before invoking the tool, and converts
any failure into a graceful ToolResult(ok=False) rather than raising.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from triage_agent.schemas import ToolCall, ToolResult

ToolFn = Callable[[BaseModel], Any]


@dataclass(frozen=True)
class Tool:
    """A registered tool: a name, description, argument schema, and callable."""

    name: str
    description: str
    args_model: type[BaseModel]
    fn: ToolFn

    def json_schema(self) -> dict[str, Any]:
        """Anthropic-style tool_use schema for this tool."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.args_model.model_json_schema(),
        }


class ToolRegistry:
    """Holds tools and dispatches ToolCalls to them safely."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def names(self) -> tuple[str, ...]:
        return tuple(self._tools)

    def schemas(self) -> list[dict[str, Any]]:
        return [tool.json_schema() for tool in self._tools.values()]

    def dispatch(self, call: ToolCall) -> ToolResult:
        tool = self._tools.get(call.name)
        if tool is None:
            return ToolResult(
                name=call.name, ok=False, error=f"Unknown tool: {call.name}"
            )
        try:
            args = tool.args_model.model_validate(call.arguments)
        except ValidationError as exc:
            return ToolResult(
                name=call.name, ok=False, error=f"Invalid arguments: {exc.errors()}"
            )
        try:
            content = tool.fn(args)
        except Exception as exc:  # noqa: BLE001 - tools must never crash the loop
            return ToolResult(
                name=call.name, ok=False, error=f"Tool execution failed: {exc}"
            )
        return ToolResult(name=call.name, ok=True, content=content)
