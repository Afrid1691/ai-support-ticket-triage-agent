# AI Support Ticket Triage Agent

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

A small LangGraph pipeline that triages support tickets the way a
first-line support team would: it reads a ticket, classifies it, scores
its urgency, and — from day 2 — drafts a reply from a built-in
knowledge base and holds it for a **human approve / edit / reject**
step before anything is ever "sent".

Nothing is sent automatically. Every classification, draft and decision
is written to an append-only audit log, so you can always see exactly
what the agent decided and why.

- **Classify** — billing, technical, account, shipping or general.
- **Score urgency** — P1 (critical) to P4 (low), from rules plus
  sentiment signals in the ticket text.
- **Draft a reply** *(day 2)* — from a small built-in knowledge base.
- **Human in the loop** *(day 2)* — approve, edit or reject every draft.
- **Audit log** — every step, append-only, JSONL.

## Try it in 30 seconds (no API key needed)

Demo mode is fully offline. The classifier and urgency scorer are
deterministic, rule-based implementations, so the whole pipeline runs
with nothing to configure:

```bash
git clone https://github.com/Afrid1691/ai-support-ticket-triage-agent.git
cd ai-support-ticket-triage-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m triage_agent --demo
```

That triages the 15 synthetic tickets in `data/sample_tickets.json`
and prints each ticket's category, urgency and the reasons behind the
score. The audit trail lands in `audit_log.jsonl`.

Run a single ticket:

```bash
python -m triage_agent --demo --ticket T-1007
```

## How it works

```mermaid
flowchart TD
    A["Support ticket"] --> B["Classify node<br/>billing / technical / account / shipping / general"]
    B --> C["Urgency node<br/>rules + sentiment signals → P1–P4"]
    C --> D["Draft reply node (day 2)<br/>built-in knowledge base"]
    D --> E["Human review (day 2)<br/>approve / edit / reject"]
    B --> F["Append-only audit log"]
    C --> F
    D --> F
    E --> F
```

Classification and urgency scoring are deterministic on purpose: a
triage decision should be reproducible, and the tests lean on that.
The live-LLM path is stubbed behind `TRIAGE_USE_LIVE_LLM` and is off
by default — demo mode never calls a model.

## Live LLM (optional, day 2)

```bash
cp .env.example .env   # then put your key in it
export TRIAGE_USE_LIVE_LLM=true
export OPENAI_API_KEY=<your-key>
```

With the flag on, the classifier delegates to the model; with it off
(the default) the rule-based demo classifier runs instead.

## Project layout

```
triage_agent/
  __init__.py      package exports
  __main__.py      CLI: triage the sample tickets in demo mode
  models.py        Ticket, Category, Urgency, TriageResult
  samples.py       loads data/sample_tickets.json
  classifier.py    deterministic demo classifier + urgency scorer
  audit.py         append-only JSONL audit log
  graph.py         LangGraph pipeline (classify → urgency)
tests/
  test_models.py   test_audit.py   test_classifier.py
  test_urgency.py  test_graph.py
data/
  sample_tickets.json   15 synthetic tickets (fictional data)
```

## Running the tests

```bash
pytest -q
```

## Roadmap

- **Day 1 (this build):** scaffold, ticket model + sample tickets,
  append-only audit log, LangGraph pipeline v1 (classify + urgency).
- **Day 2:** reply drafting from the knowledge base, human
  approve/edit/reject flow, FastAPI service.

## License

MIT — see [LICENSE](LICENSE).
