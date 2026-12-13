"""Visual styling. All dynamic text placed in HTML here is escaped."""
from __future__ import annotations

from html import escape

import streamlit as st

CSS = """
<style>
.block-container {max-width: 1120px; padding-top: 4.5rem; padding-bottom: 4rem;}
.hero {background: linear-gradient(120deg, #111633 0%, #312E81 55%, #4F46E5 100%);
       border-radius: 18px; padding: 2rem 2.2rem; margin-bottom: 1.2rem; color: #fff;}
.hero .eyebrow {font-size: .75rem; letter-spacing: .14em; text-transform: uppercase;
                color: #C7D2FE; font-weight: 600;}
.hero h1 {color: #fff; font-size: 2.1rem; margin: .35rem 0; padding: 0;}
.hero p {color: #E0E7FF; margin: 0; max-width: 640px;}
.steps {display: flex; flex-wrap: wrap; gap: .5rem; margin-top: 1.2rem;}
.steps span {background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.2);
             border-radius: 999px; padding: .28rem .8rem; font-size: .8rem; color: #fff;}
.page-title {font-size: 1.7rem; font-weight: 700; margin: 0 0 1rem;}
[data-testid="stForm"], [data-testid="stExpander"] details {background: #fff;
    border-radius: 14px; box-shadow: 0 1px 3px rgba(17,22,51,.06);}
[data-testid="stMetric"] {background: #fff; border-radius: 14px; border-top: 3px solid #4F46E5;
    box-shadow: 0 2px 8px rgba(17,22,51,.07);}
[data-testid="stMetricLabel"] p {color: #6B7280; font-weight: 600;}
[class*="st-key-card"] {background: #fff; box-shadow: 0 2px 8px rgba(17,22,51,.05);}
.outlook {border-radius: 14px; padding: 1.1rem 1.4rem; margin: .4rem 0 1rem;
          border: 1px solid; border-left-width: 7px;}
.outlook small {text-transform: uppercase; letter-spacing: .1em; font-weight: 700;
                opacity: .75;}
.outlook div {font-size: 1.5rem; font-weight: 700; margin: .15rem 0;}
.outlook p {margin: 0; color: #374151;}
.outlook.favourable {background: #ECFDF5; border-color: #059669; color: #065F46;}
.outlook.competitive {background: #FFFBEB; border-color: #D97706; color: #92400E;}
.outlook.hard {background: #FEF2F2; border-color: #DC2626; color: #991B1B;}
.chips {display: flex; flex-wrap: wrap; gap: .5rem; margin: .3rem 0 .8rem;}
.chips span {background: #EEF2FF; color: #3730A3; border-radius: 999px;
             padding: .3rem .85rem; font-size: .85rem; font-weight: 600;}
.side-brand {font-size: 1.2rem; font-weight: 700; margin-bottom: .2rem;}
.side-sub {font-size: .8rem; opacity: .7; margin-bottom: 1rem;}
</style>
"""


def apply() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero() -> None:
    steps = ("1 · Describe the role", "2 · Clarify if needed", "3 · Search live jobs",
             "4 · Get the market brief")
    chips = "".join(f"<span>{step}</span>" for step in steps)
    st.markdown(
        '<div class="hero"><div class="eyebrow">AI-powered labour market intelligence</div>'
        "<h1>Talent Market Scout</h1>"
        "<p>Describe a role to hire for and get an evidence-backed view of demand, pay and "
        f'skills from job postings.</p><div class="steps">{chips}</div></div>',
        unsafe_allow_html=True)


def page_title(text: str) -> None:
    st.markdown(f'<div class="page-title">{escape(text)}</div>', unsafe_allow_html=True)


def sidebar_brand() -> None:
    st.markdown('<div class="side-brand">🌐 Talent Market Scout</div>'
                '<div class="side-sub">Hiring intelligence agent</div>', unsafe_allow_html=True)


def outlook_card(outlook: str, explanation: str) -> None:
    style = {"Favourable": "favourable", "Competitive": "competitive",
             "Hard to fill": "hard"}[outlook]
    st.markdown(f'<div class="outlook {style}"><small>Hiring outlook</small>'
                f"<div>{escape(outlook)}</div><p>{escape(explanation)}</p></div>",
                unsafe_allow_html=True)


def chips(items: list[str]) -> None:
    body = "".join(f"<span>{escape(item)}</span>" for item in items)
    st.markdown(f'<div class="chips">{body}</div>', unsafe_allow_html=True)