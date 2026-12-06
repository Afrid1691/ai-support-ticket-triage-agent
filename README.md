# AI Support Ticket Triage Agent

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

A small LangGraph pipeline that triages support tickets the way a
first-line support team would: it reads a ticket, classifies it, scores
its urgency, drafts a reply from a built-in knowledge base — and then
**holds that draft for a human approve / edit / reject step before
anything is ever "sent"**.

Nothing is sent automatically. Every classification, draft and decision
is written to an append-only audit log, so you can always see exactly
what the agent decided and why.

- **Classify** — billing, technical, account, shipping or general.
- **Score urgency** — P1 (critical) to P4 (low), from rules plus
  sentiment signals in the ticket text.
- **Draft a reply** — from a small built-in knowledge base, one
  template per category; urgent tickets get an escalation line.
- **Human in the loop** — approve, edit or reject every draft via the
  CLI or the API. A draft can only be marked `sent` after a human
  approved it.
- **Audit log** — every step, append-only, JSONL.
- **API** — FastAPI service wiring the full pipeline end to end.

## Try it in 30 seconds (no API key needed)

Demo mode is fully offline. The classifier, urgency scorer and reply
drafts are deterministic, rule-based implementations, so the whole
pipeline runs with nothing to configure:

```bash
git clone https://github.com/Afrid1691/ai-support-ticket-triage-agent.git
cd ai-support-ticket-triage-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python demo.py
```

That triages the 15 synthetic tickets in `data/sample_tickets.json`,
prints each ticket's category, urgency and drafted reply, and ends
with a summary table. The audit trail lands in `audit_log.jsonl` and
drafts are stored in `review_state.json` for the review flow.

Run a single ticket:

```bash
python demo.py --ticket T-1007
# or: python -m triage_agent demo --ticket T-1007
```

## Human review: approve / edit / reject

Every draft starts `pending`. Review it from the CLI:

```bash
python -m triage_agent review list
python -m triage_agent review approve T-1001
python -m triage_agent review edit T-1001 --text "Hi Maya,

Custom reply text here."
python -m triage_agent review reject T-1008 --reason "Too generic"
python -m triage_agent review send T-1001   # only works after approve
```

The rules are enforced, not just documented:

- `send` on a `pending` draft fails — a draft is never marked sent
  without an approve action.
- `edit` only works while a draft is `pending`; it stays pending
  (flagged `edited`) until it is approved or rejected.
- `approve`, `reject` and `send` are one-way: an approved draft can't
  be re-approved, a rejected draft can't be sent, a sent draft can't
  be rejected.
- Every decision is audit-logged with who made it and when.

## Run the API

```bash
uvicorn triage_agent.api:app --reload
```

Then open http://127.0.0.1:8000/docs for the interactive docs.

| Method | Endpoint | What it does |
| ------ | -------- | ------------ |
| GET | `/health` | Liveness check |
| GET | `/tickets` | The 15 synthetic sample tickets |
| GET | `/tickets/{id}` | Ticket + triage result + draft |
| GET | `/tickets/{id}/triage` | Triage result + draft for one ticket |
| GET | `/drafts` | Review queue, pending first |
| POST | `/tickets/{id}/draft/approve` | Approve a draft |
| POST | `/tickets/{id}/draft/edit` | Edit a pending draft (`{"text": ...}`) |
| POST | `/tickets/{id}/draft/reject` | Reject a draft (`{"reason": ...}`) |
| POST | `/tickets/{id}/draft/send` | Mark an approved draft sent (demo only — no email is delivered) |

Invalid transitions return `409`; an unknown ticket or a ticket with
no draft yet returns `404`.

## How it works

```mermaid
flowchart TD
    A["Support ticket"] --> B["Classify node<br/>billing / technical / account / shipping / general"]
    B --> C["Urgency node<br/>rules + sentiment signals → P1–P4"]
    C --> D["Draft reply node<br/>built-in knowledge base, per category"]
    D --> E["Human review<br/>approve / edit / reject → send"]
    B --> F["Append-only audit log"]
    C --> F
    D --> F
    E --> F
```

Classification, urgency scoring and reply drafting are deterministic
on purpose: a triage decision should be reproducible, and the tests
lean on that. The live-LLM path is stubbed behind
`TRIAGE_USE_LIVE_LLM` and is off by default — demo mode never calls a
model. Wiring a real model into the classifier is a planned extension,
not part of this build.

## Project layout

```
triage_agent/
  __init__.py      package exports
  __main__.py      CLI: demo + review commands
  api.py           FastAPI service (full pipeline end to end)
  models.py        Ticket, Category, Urgency, TriageResult, DraftReply
  samples.py       loads data/sample_tickets.json
  classifier.py    deterministic demo classifier + urgency scorer
  knowledge_base.py  per-category reply templates + draft_reply()
  audit.py         append-only JSONL audit log
  graph.py         LangGraph pipeline (classify → urgency → draft)
  review.py        human-in-the-loop review store (approve/edit/reject/send)
demo.py            end-to-end demo script (all sample tickets)
eval.py            labeled-eval runner (classification + urgency accuracy)
tests/
  test_models.py   test_audit.py   test_classifier.py
  test_urgency.py  test_graph.py   test_knowledge_base.py
  test_review.py   test_api.py     test_cli.py      test_eval.py
data/
  sample_tickets.json   15 synthetic tickets (fictional data)
  eval_tickets.json     12 labeled tickets for the eval script
```

## Running the tests

```bash
pytest -q
```

91 tests, all passing.

## Evaluation

`python eval.py` runs the 12 labeled tickets in
`data/eval_tickets.json` through the demo classifier and urgency
scorer:

- **Classification accuracy: 12/12 = 100%**
- **Urgency accuracy: 11/12 = 91.7%**

The one urgency miss is E-11 ("Payment failed but money left my
account", labeled P2, predicted P1): the payment-failed rule sets a
P2 floor, but the ticket's distress language ("really worried") bumps
it one level to P1. That bump is the scorer working as designed —
tone escalates a money problem — so the label, not the scorer, is the
debatable part. These are demo-mode numbers: the classifier is
rule-based and the eval set is small and written to exercise those
same rules, so the accuracy reflects the demo, not a production
model.

## Live LLM (optional, future work)

```bash
cp .env.example .env   # then put your key in it
export TRIAGE_USE_LIVE_LLM=true
export OPENAI_API_KEY=<your-key>
```

With the flag on, the classifier delegates to the model; with it off
(the default) the rule-based demo classifier runs instead. The live
path is currently a stub that raises until it is wired up.

## Roadmap

- **Day 1:** scaffold, ticket model + sample tickets, append-only
  audit log, LangGraph pipeline v1 (classify + urgency).
- **Day 2:** reply drafting from the knowledge base, human
  approve/edit/reject flow (CLI + API), FastAPI service, labeled
  eval set + eval script, README completion.

## License

MIT — see [LICENSE](LICENSE).
