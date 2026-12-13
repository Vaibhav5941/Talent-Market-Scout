# Talent Market Scout: technical write-up

## Architecture and decisions

A LangGraph `StateGraph` with typed state and 14 single-purpose nodes, a Streamlit front end, and
services for Adzuna, the LLM and analysis.

- **The LLM decides, code counts.** The model parses requests, picks search keywords through a
  bound tool, proposes skill terms and writes the summary. Statistics, confidence and outlook are
  rules, so results are reproducible and explainable.
- **LLM output is checked.** A proposed skill counts only if it appears in posting text. A summary
  is rejected if it is not 2-3 sentences or contains a number absent from the facts.
- **Guarded tool use.** The model cannot change country or location; widening is the graph's job
  and is disclosed.
- **Honest data.** Predicted salaries are excluded, pay periods are never converted, and an API
  outage ends the run instead of looking like zero demand.

## Human-in-the-loop

`validate_request` applies deterministic rules (generic title, missing location, unknown country)
and stores up to three questions. `clarify_request` calls `interrupt()`; `MemorySaver` holds the
state; the UI collects answers and sends `Command(resume=...)` on the same `thread_id`. Vague
answers trigger one more round, after which the agent either proceeds with a disclosed assumption
or stops if role, location or country is still unknown.

## Failure modes

| Failure | Handling |
|---|---|
| Bad Adzuna keys | Clear message, run ends |
| Timeout, 5xx, 429 | Up to 3 attempts with backoff; partial pages kept and disclosed |
| LLM down or bad output | Planned searches, rule parsing, templated summary |
| Too few postings | Two broadening retries, then lower confidence and a disclosed limitation |
| Invalid report | One regeneration, then stop |

## Limitations

Single source with truncated descriptions; capped sample; the outlook is an unvalidated heuristic
without supply data; dictionaries favour tech roles; checkpoints do not survive restarts.

## What's next

SQLite or Postgres checkpointer; several data sources; embedding-based relevance; trend history to
calibrate the outlook; full-batch LLM skill extraction with an evaluation set; response caching to
save API quota; documented exchange rates if cross-currency comparison is needed.

## AI usage

I used an AI assistant to write the code.
