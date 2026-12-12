# Architecture

## Graph

```mermaid
flowchart TD
  S([START]) --> A[intake_request] --> B[validate_request]
  B -->|unclear| C[clarify_request: interrupt] --> B
  B -->|clear| D[plan_search]
  B -->|cannot proceed| X([END])
  D --> E[fetch_jobs] -->|API failed| X
  E --> F[deduplicate_jobs] --> G[evaluate_posting_count]
  G -->|too few and retries < 2| H[broaden_search] --> E
  G -->|enough or limit reached| I[analyse_demand] --> J[analyse_compensation]
  J --> K[analyse_skills] --> L[generate_market_brief] --> M[validate_report]
  M -->|valid| N[export_report] --> X
  M -->|invalid, first time| L
  M -->|invalid twice| X
```

## Nodes

| Node | Reads | Does |
|---|---|---|
| intake_request | form | Merges form fields with LLM (or rule) parsing; resets counters |
| validate_request | role, location | Deterministic rules decide the questions; max 2 rounds |
| clarify_request | pending_questions | `interrupt()`, then applies answers |
| plan_search | role, location | Titles, country, location, page limit, assumptions |
| fetch_jobs | search_plan | Model tool-calls `search_jobs`; planner fallback |
| deduplicate_jobs | job_postings | Dedupe and relevance filter |
| evaluate_posting_count | unique_postings | Logs the decision input for the router |
| broaden_search | search_plan | Retry 1: variants/radius. Retry 2: wider location |
| analyse_demand / compensation / skills | unique_postings | One section each of `analysis_results` |
| generate_market_brief | analysis_results | Builds insights, outlook, recommendations, notes |
| validate_report | market_brief | Pydantic plus cross-field checks |
| export_report | market_brief | Writes `report.json` and `report.md` |

## State (`agent/state.py`)

- Request: `form, initial_request, role, location, seniority, work_mode, currency, country`
- Clarification: `pending_questions, clarification_questions, clarification_answers, clarification_rounds`
- Search: `search_plan, job_postings, unique_postings, processing_stats, total_available, retry_count, minimum_required_postings`
- Output: `analysis_results, market_brief, report_attempts, report_problems, export_paths`
- Diagnostics: `assumptions, errors, run_notes, fatal_error`

`assumptions`, `errors` and `run_notes` use an append reducer; `analysis_results` uses a dict merge.
Values are plain JSON-like types so checkpoints serialise cleanly.

## Routing (`agent/routing.py`)

1. After validation: clarify, plan, or end.
2. After fetch: end on total API failure, so an outage is never treated as an empty market.
3. After count: broaden while `retry_count < 2` and below target, otherwise analyse.
4. After report check: export, regenerate once without the LLM summary, or end.

## Checkpointer and human-in-the-loop

The graph is compiled with `MemorySaver`; each request gets a new `thread_id`. `interrupt()` saves
the state and returns the questions. `Command(resume=answers)` on the same id re-runs
`clarify_request` from its first line, where `interrupt()` now returns the answers. So the node has
no side effects before that call. The UI keeps one graph and the thread id in `st.session_state`.
The same checkpoints allow "Continue from last checkpoint" after an unexpected error.

## Tool and data flow

`search_jobs(keyword, country, location, max_pages, distance_km)` validates arguments with Pydantic
and returns a short summary to the model plus the full postings as a tool artifact, which keeps
prompts small. The model chooses keywords and page depth. The code fixes country, location and
radius to the plan, caps calls at 6 per fetch, allows 2 model turns and always searches the
requested title.

form → state → search plan → tool → AdzunaService → postings → filter → statistics → MarketBrief
→ JSON / Markdown / UI.

## More than 200 postings

Postings are split into batches of 100. Each batch gets its own LLM skill-discovery call (on a
sample of up to 40 excerpts) and its own deterministic count over every posting. Results are merged
as sets of posting ids, so nothing is counted twice. Demand and salary statistics are pure Python
and run over the full set.
