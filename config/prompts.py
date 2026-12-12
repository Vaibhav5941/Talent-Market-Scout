"""All LLM prompts in one place."""

INTAKE_PROMPT = """Extract the hiring request from the text below.
Return only what the user actually stated; leave a field empty if it is not stated.
Do not guess a city, a discipline or a seniority level.

Request:
{request}
"""

SEARCH_PROMPT = """You are a talent market researcher. Use the search_jobs tool to collect
real job postings for this search plan.

Plan:
- Role: {role}
- Title keywords to consider: {titles}
- Country code (fixed): {country}
- Location (fixed): {location}
- Pages per keyword (maximum): {max_pages}

Call search_jobs once per keyword you think is worth searching (at least one,
at most {max_calls}). Do not invent postings; only the tool provides data.
"""

VOCABULARY_PROMPT = """Below are job posting excerpts for the role "{role}".
List technical skills and soft skills that are explicitly written in them and are NOT
already in this list: {known}.
Use the exact wording found in the text. Do not add skills that are merely implied.

Excerpts:
{excerpts}
"""

SUMMARY_PROMPT = """Write a summary of a hiring market report in exactly 2 or 3 sentences.
Use only the facts given. Do not add numbers, skills, employers or claims that are
not in the facts. Write whole numbers exactly as given.

Facts (JSON):
{facts}
"""
