"""HTTP API for the triage agent.

Thin layer over `TriageAgent`: it accepts a ticket, runs the same agent loop
the CLI uses, and returns the full run trace (decision, tool results,
policy overrides) as JSON. The single-page UI in `static/` consumes it.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from triage_agent.agent import AgentRun, TriageAgent
from triage_agent.backends import StubBackend
from triage_agent.eval import evaluate, load_golden
from triage_agent.schemas import Ticket
from triage_agent.tools import build_default_registry

_STATIC_DIR = Path(__file__).resolve().parent / "static"


class TriageRequest(BaseModel):
    """A ticket submitted for triage."""

    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    customer_id: str | None = Field(default=None, max_length=64)
    id: str = Field(default="web-ticket", max_length=64)


def _serialize(run: AgentRun) -> dict:
    decision = run.decision
    classification = decision.classification
    draft = decision.draft
    return {
        "action": decision.action.value,
        "reason": decision.reason,
        "steps": run.steps,
        "overrides": list(run.overrides),
        "classification": (
            {
                "category": classification.category.value,
                "priority": classification.priority.value,
                "confidence": classification.confidence,
            }
            if classification
            else None
        ),
        "draft": (
            {"text": draft.text, "sources": list(draft.sources)} if draft else None
        ),
        "tool_results": [
            {
                "name": result.name,
                "ok": result.ok,
                "content": result.content,
                "error": result.error,
            }
            for result in run.tool_results
        ],
    }


def create_app() -> FastAPI:
    app = FastAPI(
        title="Ticket Triage Agent",
        description="Autonomous support-ticket triage with tool-use and guardrails.",
        version="0.1.0",
    )
    agent = TriageAgent(StubBackend(), build_default_registry())

    @app.post("/api/triage")
    def triage(request: TriageRequest) -> dict:
        ticket = Ticket(
            id=request.id,
            subject=request.subject,
            body=request.body,
            customer_id=request.customer_id or None,
        )
        return _serialize(agent.run(ticket))

    @app.get("/api/examples")
    def examples() -> list[dict]:
        return [
            {
                "id": case["id"],
                "subject": case["subject"],
                "body": case["body"],
                "customer_id": case.get("customer_id"),
                "expected_action": case["expected_action"],
            }
            for case in load_golden()
        ]

    @app.get("/api/eval")
    def eval_report() -> dict:
        return evaluate()

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(_STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")
    return app
