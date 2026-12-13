# """Rendering helpers for the Streamlit app. Shows only values present in the report."""
# from __future__ import annotations

# import re

# import pandas as pd
# import streamlit as st

# from models.report import Insight, MarketBrief
# from utils.export import SYNTHETIC_BANNER, to_json, to_markdown

# BADGE = {"High": "green", "Medium": "orange", "Low": "gray"}
# OUTLOOK_COLOUR = {"Favourable": "green", "Competitive": "orange", "Hard to fill": "red"}


# def safe(text: str) -> str:
#     """Escape Markdown/LaTeX characters that may come from job postings or users."""
#     return re.sub(r"([\\`*_\[\]<>$#|~:])", r"\\\1", str(text))


# def insights(items: list[Insight]) -> None:
#     for item in items:
#         with st.container(border=True):
#             st.markdown(f"**{safe(item.finding)}**")
#             st.markdown(f":{BADGE[item.confidence]}-badge[{item.confidence} confidence] "
#                         f":blue-badge[Evidence: {item.evidence_count}]")
#             st.caption(safe(item.justification))


# def _bar(rows: list[list], label: str) -> None:
#     if not rows:
#         st.info("No data available for this chart.")
#         return
#     frame = pd.DataFrame(rows[:10], columns=[label, "Postings"])
#     st.bar_chart(frame, x=label, y="Postings", horizontal=True, sort="-Postings")


# def source_notice(brief: MarketBrief) -> None:
#     if brief.data_source == "synthetic_fixture":
#         st.warning(SYNTHETIC_BANNER)
#     else:
#         st.markdown("Job data: [Jobs by Adzuna](https://www.adzuna.co.uk)")


# def dashboard(brief: MarketBrief) -> None:
#     """Headline metrics, outlook and charts."""
#     salary = brief.metrics["salary"]
#     demand = brief.metrics["demand"]
#     skills = brief.metrics["skills"]
#     annual = salary["periods"].get("annual")
#     st.subheader("Market intelligence")
#     source_notice(brief)
#     first, second, third = st.columns(3)
#     first.metric("Relevant postings", demand["total_postings"], border=True)
#     second.metric("Median annual salary",
#                   f"{salary['currency']} {annual['median']:,.0f}" if annual else "Not available",
#                   help=f"From {annual['count']} disclosed salaries" if annual else None,
#                   border=True)
#     third.metric("Salary disclosure", f"{salary['disclosure_rate']}%", border=True)
#     colour = OUTLOOK_COLOUR[brief.hiring_outlook]
#     st.markdown(f"**Hiring outlook:** :{colour}-badge[{brief.hiring_outlook}]  "
#                 f"{safe(brief.outlook_explanation)}")
#     left, right = st.columns(2)
#     with left:
#         st.markdown("**Most requested technical skills**")
#         _bar(skills["technical"], "Skill")
#     with right:
#         st.markdown("**Top hiring employers**")
#         _bar(demand["top_employers"], "Employer")


# def detailed_report(brief: MarketBrief) -> None:
#     source_notice(brief)
#     st.subheader(safe(brief.title))
#     st.markdown(safe(brief.summary))
#     tabs = st.tabs(["Demand", "Salary", "Skills", "Recommendations", "Run notes", "Postings"])
#     with tabs[0]:
#         insights(brief.demand)
#     with tabs[1]:
#         insights(brief.compensation)
#     with tabs[2]:
#         insights(brief.skills)
#     with tabs[3]:
#         rec = brief.recommendations
#         st.markdown(f"**Job title:** {safe(rec.suggested_job_title)}")
#         st.markdown(f"**Salary band:** {safe(rec.suggested_salary_band)}")
#         st.markdown(f"**Top skills:** {safe(', '.join(rec.top_skills) or 'Not enough evidence')}")
#         st.markdown(f":{BADGE[rec.confidence]}-badge[{rec.confidence} confidence] "
#                     f":blue-badge[Evidence: {rec.evidence_count}]")
#         st.caption(safe(rec.justification))
#     with tabs[4]:
#         notes = brief.run_notes
#         st.markdown(f"**Initial request:** {safe(notes.initial_request)}")
#         for question, answer in zip(notes.clarification_questions, notes.clarification_answers):
#             st.markdown(f"**Q:** {safe(question)}  \n**A:** {safe(answer)}")
#         st.markdown(f"**Retrieved:** {notes.postings_retrieved} · **Unique analysed:** "
#                     f"{notes.unique_postings_analysed} · **Retries:** {notes.retries}")
#         for heading, lines in (("Search assumptions", notes.search_assumptions),
#                                ("Search log", notes.search_log),
#                                ("Data limitations", notes.data_limitations)):
#             st.markdown(f"**{heading}**")
#             st.markdown("\n".join(f"- {safe(line)}" for line in lines) or "- None")
#     with tabs[5]:
#         if brief.references:
#             st.dataframe(pd.DataFrame(brief.references).drop(columns="id"), hide_index=True,
#                          column_config={"url": st.column_config.LinkColumn("Posting")})
#         else:
#             st.info("No postings to list.")


# def exports(brief: MarketBrief) -> None:
#     source_notice(brief)
#     left, right = st.columns(2)
#     left.download_button("Download JSON report", to_json(brief), "market_brief.json",
#                          "application/json", width="stretch")
#     right.download_button("Download Markdown report", to_markdown(brief), "market_brief.md",
#                           "text/markdown", width="stretch")
#     st.markdown("**Preview**")
#     st.code(to_markdown(brief), language="markdown", wrap_lines=True, height=420)
"""Rendering helpers for the Streamlit app. Shows only values present in the report."""
from __future__ import annotations

import re

import altair as alt
import pandas as pd
import streamlit as st

from models.report import Insight, MarketBrief
from ui import theme
from utils.export import SYNTHETIC_BANNER, to_json, to_markdown

BADGE = {"High": "green", "Medium": "orange", "Low": "gray"}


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


def _bar(rows: list[list], label: str, colour: str = "#4F46E5", ordered: bool = False) -> None:
    """Horizontal bars with value labels; ``ordered`` keeps the given order."""
    if not rows:
        st.info("No data available for this chart.")
        return
    frame = pd.DataFrame(rows[:8], columns=[label, "Postings"])
    order = [row[0] for row in rows[:8]] if ordered else "-x"
    base = alt.Chart(frame).encode(
        y=alt.Y(f"{label}:N", sort=order, title=None, axis=alt.Axis(labelLimit=180)),
        x=alt.X("Postings:Q", title=None, axis=None,
                scale=alt.Scale(domain=[0, max(int(frame["Postings"].max()), 1) * 1.15])),
        tooltip=[label, "Postings"])
    bars = base.mark_bar(color=colour, cornerRadiusEnd=5, size=18)
    values = base.mark_text(align="left", dx=5, color="#374151").encode(text="Postings:Q")
    chart = (bars + values).properties(height=max(len(frame) * 32, 90))
    st.altair_chart(chart.configure(background="#FFFFFF").configure_view(strokeWidth=0),
                    width="stretch", theme=None)


def source_notice(brief: MarketBrief) -> None:
    if brief.data_source == "synthetic_fixture":
        st.warning(SYNTHETIC_BANNER)
    else:
        st.markdown("Job data: [Jobs by Adzuna](https://www.adzuna.co.uk)")


def _card(column, title: str, rows: list[list], label: str, **options) -> None:
    with column.container(border=True, height="stretch", key=f"card-{label}-{title}"):
        st.markdown(f"**{title}**")
        _bar(rows, label, **options)


def dashboard(brief: MarketBrief) -> None:
    """Outlook, headline metrics and charts."""
    salary = brief.metrics["salary"]
    demand = brief.metrics["demand"]
    skills = brief.metrics["skills"]
    annual = salary["periods"].get("annual")
    st.subheader("Market intelligence")
    source_notice(brief)
    theme.outlook_card(brief.hiring_outlook, brief.outlook_explanation)
    first, second, third, fourth = st.columns([1, 1.5, 1, 1])
    first.metric("Relevant postings", demand["total_postings"], border=True)
    second.metric("Median annual salary",
                  f"{salary['currency']} {annual['median']:,.0f}" if annual else "Not available",
                  help=f"From {annual['count']} disclosed salaries" if annual else None,
                  border=True)
    third.metric("Salary disclosure", f"{salary['disclosure_rate']}%", border=True)
    fourth.metric("Named employers", demand["distinct_employers"], border=True)
    left, right = st.columns(2)
    _card(left, "Most requested technical skills", skills["technical"], "Skill")
    _card(right, "Top hiring employers", demand["top_employers"], "Employer", colour="#0EA5A4")
    left, right = st.columns(2)
    _card(left, "Soft skills", skills["soft"], "Skill", colour="#8B5CF6")
    recency = [[name, count] for name, count in demand["recency"].items() if count]
    _card(right, "Posting age", recency, "Age", colour="#F59E0B", ordered=True)
    rec = brief.recommendations
    with st.container(border=True, key="card-recommendation"):
        st.markdown(f"**Recommended for your job description:** {safe(rec.suggested_job_title)}")
        theme.chips(rec.top_skills or ["Not enough evidence"])
        st.caption(f"Suggested salary band: {safe(rec.suggested_salary_band)}")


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
        theme.chips(rec.top_skills or ["Not enough evidence"])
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