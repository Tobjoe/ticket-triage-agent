import json

import pytest

from triage_agent.cli import main
from triage_agent.eval import evaluate, load_golden


def test_evaluate_returns_expected_shape():
    report = evaluate()
    assert report["n"] == 15
    for key in (
        "classification_accuracy",
        "action_accuracy",
        "escalation_precision",
        "escalation_recall",
        "correct_auto_resolve_rate",
    ):
        assert 0.0 <= report[key] <= 1.0


def test_evaluate_meets_quality_bar():
    report = evaluate()
    # The deterministic stub should classify the golden set well.
    assert report["classification_accuracy"] >= 0.8
    assert report["action_accuracy"] >= 0.8
    assert report["escalation_recall"] >= 0.8


def test_golden_set_loads():
    golden = load_golden()
    assert len(golden) == 15
    assert all("expected_action" in c for c in golden)


def test_cli_run(tmp_path, capsys):
    ticket = {"id": "c1", "subject": "forgot password", "body": "cannot login, forgot password"}
    path = tmp_path / "ticket.json"
    path.write_text(json.dumps(ticket))
    assert main(["run", str(path)]) == 0
    out = capsys.readouterr().out
    assert "Action:" in out
    assert "auto_resolve" in out


def test_cli_eval_writes_report(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["eval"]) == 0
    out = capsys.readouterr().out
    assert "Classification accuracy" in out
    report = json.loads((tmp_path / "eval_report.json").read_text())
    assert report["n"] == 15


def test_cli_requires_subcommand():
    with pytest.raises(SystemExit):
        main([])
