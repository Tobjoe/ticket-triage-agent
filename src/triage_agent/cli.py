"""Command-line interface: `triage-agent run <ticket.json>` and
`triage-agent eval`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from triage_agent.agent import AgentRun, TriageAgent
from triage_agent.backends import StubBackend
from triage_agent.eval import evaluate
from triage_agent.schemas import Ticket
from triage_agent.tools import build_default_registry

_REPORT_PATH = Path("eval_report.json")


def _load_ticket(path: str) -> Ticket:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Ticket(
        id=data["id"],
        subject=data["subject"],
        body=data["body"],
        customer_id=data.get("customer_id"),
    )


def _format_run(run: AgentRun) -> str:
    d = run.decision
    lines = [
        f"Action:     {d.action.value}",
        f"Reason:     {d.reason}",
        f"Steps:      {run.steps}",
        f"Overrides:  {', '.join(run.overrides) or 'none'}",
    ]
    if d.classification:
        c = d.classification
        lines.append(
            f"Category:   {c.category.value} | priority={c.priority.value} "
            f"| confidence={c.confidence:.2f}"
        )
    if d.draft:
        lines.append(f"Draft:      {d.draft.text}")
        lines.append(f"Sources:    {', '.join(d.draft.sources) or 'none'}")
    return "\n".join(lines)


def _cmd_run(args: argparse.Namespace) -> int:
    ticket = _load_ticket(args.ticket)
    agent = TriageAgent(StubBackend(), build_default_registry())
    print(_format_run(agent.run(ticket)))
    return 0


def _format_eval_table(report: dict) -> str:
    rows = [
        ("Tickets", report["n"]),
        ("Classification accuracy", report["classification_accuracy"]),
        ("Action accuracy", report["action_accuracy"]),
        ("Escalation precision", report["escalation_precision"]),
        ("Escalation recall", report["escalation_recall"]),
        ("Correct auto-resolve rate", report["correct_auto_resolve_rate"]),
    ]
    width = max(len(label) for label, _ in rows)
    return "\n".join(f"{label:<{width}} : {value}" for label, value in rows)


def _cmd_eval(_args: argparse.Namespace) -> int:
    report = evaluate()
    print(_format_eval_table(report))
    _REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nWrote {_REPORT_PATH}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn

        from triage_agent.web import create_app
    except ImportError:
        print(
            "The web UI needs extra dependencies. Install them with:\n"
            "    pip install -e '.[web]'",
            file=sys.stderr,
        )
        return 1
    uvicorn.run(create_app(), host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="triage-agent")
    sub = parser.add_subparsers(dest="command", required=True)
    run_p = sub.add_parser("run", help="Triage a single ticket JSON file")
    run_p.add_argument("ticket", help="Path to a ticket JSON file")
    run_p.set_defaults(func=_cmd_run)
    eval_p = sub.add_parser("eval", help="Run the golden-set evaluation")
    eval_p.set_defaults(func=_cmd_eval)
    serve_p = sub.add_parser("serve", help="Run the web UI")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8000)
    serve_p.set_defaults(func=_cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
