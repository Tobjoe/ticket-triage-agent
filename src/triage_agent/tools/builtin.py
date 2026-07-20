"""Built-in tools for the triage agent and a factory to build a registry."""

from __future__ import annotations

from pydantic import BaseModel, Field

from triage_agent.tools.data import load_customers, load_knowledge_base
from triage_agent.tools.registry import Tool, ToolRegistry


class SearchKbArgs(BaseModel):
    query: str = Field(min_length=1, description="Search terms for the knowledge base")
    limit: int = Field(default=3, ge=1, le=10)


class LookupCustomerArgs(BaseModel):
    customer_id: str = Field(min_length=1)


class CreateReplyArgs(BaseModel):
    text: str = Field(min_length=1)
    sources: list[str] = Field(default_factory=list)


class EscalateArgs(BaseModel):
    reason: str = Field(min_length=1)


class TagTicketArgs(BaseModel):
    tags: list[str] = Field(min_length=1)


def _score(article: dict, terms: list[str]) -> int:
    haystack = " ".join(
        [article["title"], article["content"], " ".join(article["tags"])]
    ).lower()
    return sum(1 for term in terms if term in haystack)


def search_kb(args: SearchKbArgs) -> list[dict]:
    terms = [t for t in args.query.lower().split() if t]
    scored = (
        (_score(article, terms), article) for article in load_knowledge_base()
    )
    hits = sorted(
        (pair for pair in scored if pair[0] > 0),
        key=lambda pair: pair[0],
        reverse=True,
    )
    return [
        {"id": a["id"], "title": a["title"], "content": a["content"]}
        for _, a in hits[: args.limit]
    ]


def lookup_customer(args: LookupCustomerArgs) -> dict | None:
    for customer in load_customers():
        if customer["id"] == args.customer_id:
            return dict(customer)
    return None


def create_reply(args: CreateReplyArgs) -> dict:
    return {"text": args.text, "sources": list(args.sources)}


def escalate(args: EscalateArgs) -> dict:
    return {"escalated": True, "reason": args.reason}


def tag_ticket(args: TagTicketArgs) -> dict:
    return {"tags": list(args.tags)}


def build_default_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        Tool(
            "search_kb",
            "Search the knowledge base for relevant articles.",
            SearchKbArgs,
            search_kb,
        )
    )
    registry.register(
        Tool(
            "lookup_customer",
            "Look up a customer record in the CRM by id.",
            LookupCustomerArgs,
            lookup_customer,
        )
    )
    registry.register(
        Tool("create_reply", "Draft a reply to the customer.", CreateReplyArgs, create_reply)
    )
    registry.register(
        Tool("escalate", "Escalate the ticket to a human agent.", EscalateArgs, escalate)
    )
    registry.register(
        Tool("tag_ticket", "Attach tags to the ticket.", TagTicketArgs, tag_ticket)
    )
    return registry
