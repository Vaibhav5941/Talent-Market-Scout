"""Rendering helpers for the Streamlit app. Shows only values present in the report."""
from __future__ import annotations

import re

import pandas as pd
import streamlit as st

from models.report import Insight, MarketBrief
from utils.export import SYNTHETIC_BANNER, to_json, to_markdown

BADGE = {"High": "green", "Medium": "orange", "Low": "gray"}
OUTLOOK_COLOUR = {"Favourable": "green", "Competitive": "orange", "Hard to fill": "red"}


def safe(text: str) -> str:
    """Escape Markdown/LaTeX characters that may come from job postings or users."""
    return re.sub(r"([\\`*_\[\]<>$#|~:])", r"\\\1", str(text))


def insights(items: list[Insight]) -> None:
    for item in items:
        with st.container(border=True):
            st.markdown(f"**{safe(item.finding)}**")
            st.markdown(f":{BADGE[item.confidence]}-badge[{item.confidence} confidence] "
                        f":blue-badge[Evidence: {item.evidence_count}]")
            st.caption(safe(item.justification))


def _bar(rows: list[list], label: str) -> None:
    if not rows:
        st.info("No data available for this chart.")
        return
    frame = pd.DataFrame(rows[:10], columns=[label, "Postings"])
    st.bar_chart(frame, x=label, y="Postings", horizontal=True, sort="-Postings")


def source_notice(brief: MarketBrief) -> None:
    if brief.data_source == "synthetic_fixture":
        st.warning(SYNTHETIC_BANNER)
    else:
        st.markdown("Job data: [Jobs by Adzuna](https://www.adzuna.co.uk)")


def dashboard(brief: MarketBrief) -> None:
    """Headline metrics, outlook and charts."""
    salary = brief.metrics["salary"]
    demand = brief.metrics["demand"]
    skills = brief.metrics["skills"]
    annual = salary["periods"].get("annual")
    st.subheader("Market intelligence")
    source_notice(brief)
    first, second, third = st.columns(3)
    first.metric("Relevant postings", demand["total_postings"], border=True)
    second.metric("Median annual salary",
                  f"{salary['currency']} {annual['median']:,.0f}" if annual else "Not available",
                  help=f"From {annual['count']} disclosed salaries" if annual else None,
                  border=True)
    third.metric("Salary disclosure", f"{salary['disclosure_rate']}%", border=True)
    colour = OUTLOOK_COLOUR[brief.hiring_outlook]
    st.markdown(f"**Hiring outlook:** :{colour}-badge[{brief.hiring_outlook}]  "
                f"{safe(brief.outlook_explanation)}")
    left, right = st.columns(2)
    with left:
        st.markdown("**Most requested technical skills**")
        _bar(skills["technical"], "Skill")
    with right:
        st.markdown("**Top hiring employers**")
        _bar(demand["top_employers"], "Employer")


def detailed_report(brief: MarketBrief) -> None:
    source_notice(brief)
    st.subheader(safe(brief.title))
    st.markdown(safe(brief.summary))
    tabs = st.tabs(["Demand", "Salary", "Skills", "Recommendations", "Run notes", "Postings"])
    with tabs[0]:
        insights(brief.demand)
    with tabs[1]:
        insights(brief.compensation)
    with tabs[2]:
        insights(brief.skills)
    with tabs[3]:
        rec = brief.recommendations
        st.markdown(f"**Job title:** {safe(rec.suggested_job_title)}")
        st.markdown(f"**Salary band:** {safe(rec.suggested_salary_band)}")
        st.markdown(f"**Top skills:** {safe(', '.join(rec.top_skills) or 'Not enough evidence')}")
        st.markdown(f":{BADGE[rec.confidence]}-badge[{rec.confidence} confidence] "
                    f":blue-badge[Evidence: {rec.evidence_count}]")
        st.caption(safe(rec.justification))
    with tabs[4]:
        notes = brief.run_notes
        st.markdown(f"**Initial request:** {safe(notes.initial_request)}")
        for question, answer in zip(notes.clarification_questions, notes.clarification_answers):
            st.markdown(f"**Q:** {safe(question)}  \n**A:** {safe(answer)}")
        st.markdown(f"**Retrieved:** {notes.postings_retrieved} · **Unique analysed:** "
                    f"{notes.unique_postings_analysed} · **Retries:** {notes.retries}")
        for heading, lines in (("Search assumptions", notes.search_assumptions),
                               ("Search log", notes.search_log),
                               ("Data limitations", notes.data_limitations)):
            st.markdown(f"**{heading}**")
            st.markdown("\n".join(f"- {safe(line)}" for line in lines) or "- None")
    with tabs[5]:
        if brief.references:
            st.dataframe(pd.DataFrame(brief.references).drop(columns="id"), hide_index=True,
                         column_config={"url": st.column_config.LinkColumn("Posting")})
        else:
            st.info("No postings to list.")


def exports(brief: MarketBrief) -> None:
    source_notice(brief)
    left, right = st.columns(2)
    left.download_button("Download JSON report", to_json(brief), "market_brief.json",
                         "application/json", width="stretch")
    right.download_button("Download Markdown report", to_markdown(brief), "market_brief.md",
                          "text/markdown", width="stretch")
    st.markdown("**Preview**")
    st.code(to_markdown(brief), language="markdown", wrap_lines=True, height=420)
