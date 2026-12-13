# Sample run: ambiguous request

**Generated from the live Adzuna API.**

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

- Model searched 'Software Engineer' in Austin (us): 150 postings, 3 page(s)
- Model searched 'software developer' in Austin (us): 150 postings, 3 page(s)
- Attempt 1: 241 unique relevant postings (target 15).

## Outputs

- [report.md](report.md)
- [report.json](report.json)
