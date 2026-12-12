# Sample run: ambiguous request

**SYNTHETIC TEST DATA. These postings are invented fixtures used to demonstrate the software. This is NOT market research.**

Input: `Engineer, Texas` · thread_id: `sample-ambiguous_request`

## Clarification

- Q: Which engineering discipline do you mean: software, civil, mechanical, electrical or another?
  - A: software

- Q: Is there a specific city in Texas, or should I search the whole area?
  - A: Austin

## Final search plan

```json
{
  "titles": [
    "Software Engineer",
    "software developer",
    "software development engineer"
  ],
  "country": "us",
  "where": "Austin",
  "requested_location": "Austin",
  "distance_km": null,
  "max_pages": 3,
  "broadening_level": 0,
  "assumptions": [
    "Country code 'us' inferred for 'Austin'."
  ]
}
```

## Search log

- No LLM configured: rule-based parsing and templated summary used.
- Planner searched 'Software Engineer' in Austin (us): 42 postings, 1 page(s)
- Planner searched 'software developer' in Austin (us): 42 postings, 1 page(s)
- Planner searched 'software development engineer' in Austin (us): 42 postings, 1 page(s)
- Attempt 1: 70 unique relevant postings (target 15).

## Outputs

- [report.md](report.md)
- [report.json](report.json)
