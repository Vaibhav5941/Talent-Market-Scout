# Sample run: clear request

**SYNTHETIC TEST DATA. These postings are invented fixtures used to demonstrate the software. This is NOT market research.**

Input: `Data Analyst, Bangalore` · thread_id: `sample-clear_request`

## Clarification

None needed.

## Final search plan

```json
{
  "titles": [
    "Data Analyst",
    "business intelligence analyst",
    "reporting analyst"
  ],
  "country": "in",
  "where": "Bangalore",
  "requested_location": "Bangalore",
  "distance_km": null,
  "max_pages": 3,
  "broadening_level": 0,
  "assumptions": [
    "Country code 'in' inferred for 'Bangalore'."
  ]
}
```

## Search log

- No LLM configured: rule-based parsing and templated summary used.
- Planner searched 'Data Analyst' in Bangalore (in): 42 postings, 1 page(s)
- Planner searched 'business intelligence analyst' in Bangalore (in): 42 postings, 1 page(s)
- Planner searched 'reporting analyst' in Bangalore (in): 42 postings, 1 page(s)
- Attempt 1: 67 unique relevant postings (target 15).

## Outputs

- [report.md](report.md)
- [report.json](report.json)
