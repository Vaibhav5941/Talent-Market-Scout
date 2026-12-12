"""Render a validated MarketBrief as JSON or Markdown."""
from __future__ import annotations

from pathlib import Path

from models.report import Insight, MarketBrief

SYNTHETIC_BANNER = ("SYNTHETIC TEST DATA. These postings are invented fixtures used to "
                    "demonstrate the software. This is NOT market research.")


def to_json(brief: MarketBrief) -> str:
    return brief.model_dump_json(indent=2)


def _escape(value: str) -> str:
    return value.replace("|", "\\|").replace("[", "\\[").replace("]", "\\]")


def _insights(items: list[Insight]) -> str:
    return "\n".join(
        f"- **{_escape(i.finding)}**  \n  Confidence: {i.confidence} · Evidence: "
        f"{i.evidence_count} · {_escape(i.justification)}" for i in items)


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {_escape(i)}" for i in items) or "- None"


def to_markdown(brief: MarketBrief) -> str:
    rec, notes = brief.recommendations, brief.run_notes
    parts = [f"# {brief.title}", f"_Generated {brief.generated_at}_"]
    if brief.data_source == "synthetic_fixture":
        parts.append(f"> **{SYNTHETIC_BANNER}**")
    pairs = zip(notes.clarification_questions, notes.clarification_answers)
    qa = [f"Q: {q}\n  A: {a}" for q, a in pairs]
    parts += [
        "## Summary", brief.summary,
        "## Hiring outlook", f"**{brief.hiring_outlook}**: {brief.outlook_explanation}",
        "## Demand and volume", _insights(brief.demand),
        "## Compensation", _insights(brief.compensation),
        "## Skills", _insights(brief.skills),
        "## Recommendations",
        f"- Job title: {rec.suggested_job_title}\n- Salary band: {rec.suggested_salary_band}\n"
        f"- Top skills: {', '.join(rec.top_skills) or 'not enough evidence'}\n"
        f"- Confidence: {rec.confidence} · Evidence: {rec.evidence_count} · {rec.justification}",
        "## Run notes",
        f"**Initial request:** {_escape(notes.initial_request)}",
        "**Clarifications:**\n" + _bullets(qa),
        "**Search assumptions:**\n" + _bullets(notes.search_assumptions),
        "**Search log:**\n" + _bullets(notes.search_log),
        f"**Postings retrieved:** {notes.postings_retrieved} · **Unique analysed:** "
        f"{notes.unique_postings_analysed} · **Retries:** {notes.retries}",
        "**Data limitations:**\n" + _bullets(notes.data_limitations),
    ]
    if brief.references:
        parts += ["## Posting references", "\n".join(
            f"- [{_escape(r['title'])}, {_escape(r['company'] or 'employer not stated')}]"
            f"({r['url'].replace(')', '%29')})" for r in brief.references if r.get("url"))]
    source = ("Job data: synthetic fixtures." if brief.data_source == "synthetic_fixture"
              else "Job data: [Jobs by Adzuna](https://www.adzuna.co.uk) via the Adzuna API.")
    parts.append(source)
    return "\n\n".join(parts) + "\n"


def export_brief(brief: MarketBrief, directory: Path) -> dict[str, str]:
    directory.mkdir(parents=True, exist_ok=True)
    paths = {"json": directory / "report.json", "markdown": directory / "report.md"}
    paths["json"].write_text(to_json(brief), encoding="utf-8")
    paths["markdown"].write_text(to_markdown(brief), encoding="utf-8")
    return {name: str(path) for name, path in paths.items()}
