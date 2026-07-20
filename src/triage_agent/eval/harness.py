"""Offline eval harness.

Runs the agent (StubBackend) over a golden set and computes classification
accuracy, escalation precision/recall, and correct auto-resolve rate. All
numbers are real and reproducible because the stub is deterministic.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from triage_agent.agent import TriageAgent
from triage_agent.backends import StubBackend
from triage_agent.schemas import Action, Ticket
from triage_agent.tools import build_default_registry

_GOLDEN = Path(__file__).resolve().parents[3] / "data" / "golden_set.json"


@dataclass(frozen=True)
class CaseResult:
    id: str
    expected_category: str
    predicted_category: str
    expected_action: str
    predicted_action: str

    @property
    def category_correct(self) -> bool:
        return self.expected_category == self.predicted_category

    @property
    def action_correct(self) -> bool:
        return self.expected_action == self.predicted_action


def load_golden(path: Path | None = None) -> list[dict]:
    with (path or _GOLDEN).open(encoding="utf-8") as fh:
        return json.load(fh)


def _run_case(agent: TriageAgent, case: dict) -> CaseResult:
    ticket = Ticket(
        id=case["id"],
        subject=case["subject"],
        body=case["body"],
        customer_id=case.get("customer_id"),
    )
    run = agent.run(ticket)
    predicted_cat = (
        run.decision.classification.category.value
        if run.decision.classification
        else "general"
    )
    return CaseResult(
        id=case["id"],
        expected_category=case["expected_category"],
        predicted_category=predicted_cat,
        expected_action=case["expected_action"],
        predicted_action=run.decision.action.value,
    )


def _prf(results: list[CaseResult]) -> dict[str, float]:
    esc = Action.ESCALATE.value
    tp = sum(1 for r in results if r.predicted_action == esc and r.expected_action == esc)
    fp = sum(1 for r in results if r.predicted_action == esc and r.expected_action != esc)
    fn = sum(1 for r in results if r.predicted_action != esc and r.expected_action == esc)
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    return {"precision": precision, "recall": recall}


def evaluate(golden: list[dict] | None = None) -> dict:
    cases = golden if golden is not None else load_golden()
    agent = TriageAgent(StubBackend(), build_default_registry())
    results = [_run_case(agent, c) for c in cases]
    total = len(results)
    cat_acc = sum(r.category_correct for r in results) / total
    act_acc = sum(r.action_correct for r in results) / total
    esc = _prf(results)
    auto = Action.AUTO_RESOLVE.value
    auto_total = sum(1 for r in results if r.expected_action == auto)
    auto_correct = sum(
        1 for r in results if r.expected_action == auto and r.predicted_action == auto
    )
    return {
        "n": total,
        "classification_accuracy": round(cat_acc, 3),
        "action_accuracy": round(act_acc, 3),
        "escalation_precision": round(esc["precision"], 3),
        "escalation_recall": round(esc["recall"], 3),
        "correct_auto_resolve_rate": round(auto_correct / auto_total, 3) if auto_total else 0.0,
        "cases": [r.__dict__ for r in results],
    }
