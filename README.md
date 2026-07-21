# Ticket Triage Agent

![Python](https://img.shields.io/badge/python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-3776AB?style=flat-square)
![Tests](https://img.shields.io/badge/tests-51%20passing-3fb950?style=flat-square)
![Coverage](https://img.shields.io/badge/coverage-97%25-3fb950?style=flat-square)
![Offline](https://img.shields.io/badge/no%20API%20key-required-3fb950?style=flat-square)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-3776AB?style=flat-square&logo=pydantic&logoColor=white)

An autonomous support-ticket triage agent built from scratch in Python — **no
LangChain**. An incoming ticket is classified, enriched with knowledge-base and
CRM lookups via tool-use, and either **auto-resolved**, **drafted for human
review**, or **escalated**. Confidence thresholds and guardrails decide when a
human must stay in the loop.

This project showcases: a **hand-rolled agent loop**, **tool-use with validated
schemas**, **structured output** (Pydantic v2), **confidence-gated escalation**,
**human-in-the-loop**, and **guardrails** (PII detection, prompt-injection
heuristics, output filtering).

## The problem

Support teams drown in repetitive tickets. Full automation is risky: a wrong
auto-reply on a billing or legal issue, or a reply leaking a customer's card
number, is worse than a slow human. The goal is to **safely automate the easy
80%** while **reliably escalating** anything sensitive, ambiguous, or unsafe.

## Demo

A real, unedited run of the CLI on a golden-set ticket
(`triage-agent run data/g01.json`) — the image below is a render of the actual
terminal output:

![Terminal demo of triage-agent run](docs/demo-run.png)

The agent classified the ticket as `account` at 0.90 confidence, matched three
knowledge-base articles, drafted a reply, and — since the category is safe and
confidence is above threshold — chose `auto_resolve` with no policy overrides.

## How it works

```mermaid
flowchart TD
    A[Incoming ticket] --> B{Input guardrails}
    B -- invalid / injection --> E[Escalate to human]
    B -- ok --> C[LLM backend proposes step]
    C -- tool calls --> D[ToolRegistry dispatch]
    D -->|validate args + execute| C
    C -- terminal proposal --> P{Policy engine}
    P -- confidence < threshold --> E
    P -- billing/legal + auto_resolve --> R[Draft for review]
    P -- draft leaks PII --> E
    P -- safe + confident --> AR[Auto-resolve]
    P -- moderate confidence --> R
    R --> H[Human agent]
    E --> H
```

Tools available to the agent (each with a validated JSON schema for `tool_use`):
`search_kb`, `lookup_customer`, `create_reply`, `escalate`, `tag_ticket`.

## Design decisions and tradeoffs

- **Hand-rolled loop, not a framework.** The loop is ~90 readable lines and
  makes the control flow — propose → dispatch → feed back → terminate —
  explicit and fully testable. No hidden prompt magic.
- **Policy is enforced by the loop, not trusted to the LLM.** The backend only
  *proposes* an action. The agent independently applies the confidence
  threshold, the sensitive-category rule (billing/legal never auto-resolve),
  and the output PII filter, overriding the proposal when needed. This is
  defence-in-depth: even a compromised or mistaken model cannot bypass policy.
- **Guardrails at both boundaries.** Input guardrails (empty/oversized text,
  prompt-injection heuristics) run before the model is ever invoked. Output
  guardrails (PII/Luhn-checked card, IBAN, email) run before any reply is
  released. Placing checks at the boundaries keeps the trusted core small.
- **Two backends behind one interface.** `AnthropicBackend` maps the interface
  onto the real tool-use API; `StubBackend` is a deterministic rule-based
  classifier. All tests and eval use the stub — **zero network, fully
  reproducible** — while the agent loop, tool dispatch, confidence logic, and
  guardrails under test are the real production code.
- **Immutable data throughout.** Frozen Pydantic models and dataclasses make
  the run trace safe to pass around and eval on.

## Eval (real offline numbers)

Run over a 15-ticket golden set with ground-truth category + action, using the
deterministic `StubBackend` (`triage-agent eval`):

| Metric                     | Value |
|----------------------------|-------|
| Tickets                    | 15    |
| Classification accuracy    | 1.000 |
| Action accuracy            | 0.933 |
| Escalation precision       | 1.000 |
| Escalation recall          | 1.000 |
| Correct auto-resolve rate  | 0.857 |

Escalation precision/recall of 1.0 means the agent escalated **exactly** the
tickets that should be escalated — no unsafe auto-replies, no false alarms. The
one action miss is a single-keyword "export my data" ticket the stub rated at
moderate (0.7) confidence, so it was drafted for review instead of
auto-resolved — a **safe** miss by design.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[web,dev]"
```

## Web UI

```bash
.venv/bin/triage-agent serve   # http://127.0.0.1:8000
```

A single-page UI (FastAPI + vanilla JS, no build step) that runs the same agent
loop as the CLI and shows the decision, the policy overrides that produced it,
the drafted reply, and the full tool trace. Golden-set tickets are one click
away, and the header shows the live eval metrics.

![Web UI showing a billing ticket held back for human review](docs/web-ui.jpg)

Endpoints: `POST /api/triage`, `GET /api/examples`, `GET /api/eval`.

## Example run

```bash
# Single ticket
cat > /tmp/ticket.json <<'JSON'
{"id": "demo-1", "subject": "Forgot my password",
 "body": "I forgot my password and cannot login.", "customer_id": "cust-001"}
JSON
.venv/bin/triage-agent run /tmp/ticket.json

# Evaluation over the golden set (writes eval_report.json)
.venv/bin/triage-agent eval
```

Example output:

```
Action:     auto_resolve
Reason:     High-confidence classification with KB match.
Steps:      2
Overrides:  none
Category:   account | priority=medium | confidence=0.90
Draft:      Thanks for reaching out. To reset your password, go to the login page and click 'Forgot password'. Enter your email and follow the link we send you. The link expires after 30 minutes.
Sources:    kb-001, kb-004, kb-003
```

## Tests

```bash
.venv/bin/pytest --cov=triage_agent
.venv/bin/ruff check src tests
```

51 tests, 97% line coverage (agent/tools/guardrails/schemas/eval all >= 97%).

## Project layout

```
src/triage_agent/
  schemas/     Pydantic models: Ticket, Classification, DraftReply, AgentDecision, tool I/O
  tools/       ToolRegistry + built-in tools over synthetic KB / mock CRM
  backends/    LLMBackend protocol, StubBackend (offline), AnthropicBackend (real)
  guardrails/  input validation, PII detection, prompt-injection, output filter
  agent/       the hand-rolled loop + policy engine
  eval/        golden-set harness (accuracy, escalation P/R, auto-resolve rate)
  web/         FastAPI app + single-page UI (static/)
  cli.py       triage-agent run / eval / serve
data/          knowledge_base.json, customers.json, golden_set.json
```

## Limitations (honest)

- **The stub is a keyword classifier, not an LLM.** Eval numbers reflect the
  agent *machinery* (loop, tools, gating, guardrails) driving a simple,
  deterministic classifier — not the accuracy of a real model. The real
  `AnthropicBackend` is implemented against the same interface but is untested
  here because no API key or network is available.
- **PII/injection detection is heuristic.** Regex + Luhn catch common cases;
  they are not a substitute for a dedicated DLP / injection-defence system.
- **Small golden set (15).** Enough to demonstrate the eval harness and the
  safety properties, not to make statistical claims.
- **KB retrieval is lexical** (keyword overlap), not embedding-based.
- Single-tenant, in-memory synthetic data; no persistence or auth.
