# """Talent Market Scout: Streamlit entry point (``streamlit run app.py``)."""

# from __future__ import annotations

# import streamlit as st

# from agent.graph import build_graph, get_values, pending_interrupt
# from config.settings import load_settings
# from models.report import MarketBrief
# from services.adzuna_service import SETUP_HELP
# from ui import components, workflow

# st.set_page_config(page_title="Talent Market Scout", page_icon="🌐", layout="wide")

# if "settings" not in st.session_state:
#     st.session_state.settings = load_settings()
# settings = st.session_state.settings
# if "graph" not in st.session_state:
#     # One graph (and MemorySaver) per browser session keeps paused threads alive.
#     try:
#         st.session_state.graph = build_graph(settings)
#     except Exception as exc:  # e.g. a malformed LLM configuration
#         st.error(f"Could not start the workflow ({type(exc).__name__}). Check your .env file.")
#         st.stop()
# st.session_state.setdefault("thread_id", "")
# st.session_state.setdefault("run_error", "")

# with st.sidebar:
#     st.title("Talent Market Scout")
#     page = st.radio("Navigation", ["Dashboard", "Detailed report", "Export", "Setup"])
#     st.divider()
#     st.caption(f"Adzuna API: {'configured' if settings.has_adzuna else 'not configured'}")
#     st.caption(f"LLM: {settings.llm_model if settings.has_llm else 'not configured'}")
#     if st.session_state.thread_id:
#         st.caption(f"Thread: {st.session_state.thread_id[:8]}")

# values = (
#     get_values(st.session_state.graph, st.session_state.thread_id)
#     if st.session_state.thread_id
#     else {}
# )
# brief = (
#     MarketBrief.model_validate(values["market_brief"])
#     if values.get("market_brief") and not values.get("report_problems")
#     else None
# )


# def request_form() -> None:
#     with st.form("request"):
#         st.subheader("Hiring request")
#         left, right = st.columns(2)
#         role = left.text_input("Job role", placeholder="Data Analyst")
#         location = right.text_input("Location", placeholder="Bangalore")
#         seniority = left.selectbox(
#             "Seniority",
#             ["", "Intern", "Junior", "Mid", "Senior", "Lead"],
#             format_func=lambda v: v or "Not specified",
#         )
#         work_mode = right.selectbox(
#             "Work mode", ["", "On-site", "Hybrid", "Remote"], format_func=lambda v: v or "Any"
#         )
#         currency = left.selectbox(
#             "Currency",
#             ["Local", "INR", "USD", "GBP", "EUR", "CAD", "AUD", "SGD"],
#             help="Figures are reported in the market's own currency.",
#         )
#         extra = st.text_area(
#             "Additional information (optional)",
#             placeholder="e.g. fintech team, needs stakeholder-facing work",
#         )
#         submitted = st.form_submit_button(
#             "Analyse market", type="primary", disabled=not settings.has_adzuna
#         )
#     if submitted:
#         workflow.run(
#             form={
#                 "role": role,
#                 "location": location,
#                 "seniority": seniority,
#                 "work_mode": work_mode,
#                 "currency": currency,
#                 "additional_info": extra,
#             }
#         )
#         st.rerun()


# def clarification_form(payload: dict) -> None:
#     st.info("I need a little more detail before searching. The workflow is paused.")
#     key = f"{st.session_state.thread_id}-{payload['round']}"
#     with st.form(f"clarify-{key}"):
#         answers = {
#             q["field"]: st.text_input(components.safe(q["question"]), key=f"{key}-{q['field']}")
#             for q in payload["questions"]
#         }
#         resumed = st.form_submit_button("Submit answers and continue", type="primary")
#     if resumed:
#         workflow.run(answers=answers)  # same thread_id, Command(resume=answers)
#         st.rerun()


# def dashboard_page() -> None:
#     st.title("Talent Market Scout")
#     st.markdown("**AI-powered labour market intelligence**")
#     st.caption(
#         "Describe a role to hire for. The agent asks about anything unclear, searches "
#         "live job postings and writes an evidence-backed market brief."
#     )
#     if not settings.has_adzuna:
#         st.error(SETUP_HELP)
#     if not settings.has_llm:
#         st.warning(
#             "No LLM configured. Rule-based parsing, planned searches and a templated "
#             "summary will be used. See the Setup page."
#         )
#     paused = (
#         pending_interrupt(st.session_state.graph, st.session_state.thread_id)
#         if st.session_state.thread_id
#         else None
#     )
#     if paused:  # shown above the request form so it cannot be missed
#         clarification_form(paused)
#     request_form()
#     if st.session_state.run_error:
#         st.error(st.session_state.run_error)
#         if st.button("Continue from last checkpoint"):
#             workflow.run()
#             st.rerun()
#     if not st.session_state.thread_id or paused:
#         return
#     if values.get("fatal_error"):
#         st.error(values["fatal_error"])
#     elif values.get("search_plan"):
#         st.subheader("Search progress")
#         workflow.progress_counts(values)
#     if brief:
#         if values.get("errors"):
#             st.warning("Completed with problems. See Run notes in the detailed report.")
#         components.dashboard(brief)


# def setup_page() -> None:
#     st.header("Setup")
#     st.markdown(
#         "1. Copy `.env.example` to `.env`.\n"
#         "2. Get an Adzuna app ID and key at "
#         "[developer.adzuna.com](https://developer.adzuna.com/).\n"
#         "3. Set `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`.\n"
#         "4. Set `LLM_PROVIDER` (gemini, openai or anthropic) and `LLM_API_KEY`.\n"
#         "5. Restart the app and reload this page."
#     )


# if page == "Dashboard":
#     dashboard_page()
# elif page == "Setup":
#     setup_page()
# else:
#     st.title(page)
#     if brief is None:
#         st.info("No report yet. Run an analysis from the Dashboard.")
#     elif page == "Detailed report":
#         components.detailed_report(brief)
#     else:
#         components.exports(brief)
"""Talent Market Scout: Streamlit entry point (``streamlit run app.py``)."""

from __future__ import annotations
from pathlib import Path
import streamlit as st

from agent.graph import build_graph, get_values, pending_interrupt
from config.settings import load_settings
from models.report import MarketBrief
from services.adzuna_service import SETUP_HELP
from ui import components, theme, workflow
ICON = Path(__file__).parent / "assets" / "image1.jpg"
st.set_page_config(
    page_title="Talent Market Scout",
    page_icon=str(ICON) if ICON.exists() else "📊",
    layout="wide",
)
ICON = Path(__file__).parent / "assets" / "image1.jpg"

st.set_page_config(
    page_title="Talent Market Scout",
    page_icon=str(ICON) if ICON.exists() else "📊",
    layout="wide",
)

theme.apply()

if "settings" not in st.session_state:
    st.session_state.settings = load_settings()
settings = st.session_state.settings
if "graph" not in st.session_state:
    # One graph (and MemorySaver) per browser session keeps paused threads alive.
    try:
        st.session_state.graph = build_graph(settings)
    except Exception as exc:  # e.g. a malformed LLM configuration
        st.error(f"Could not start the workflow ({type(exc).__name__}). Check your .env file.")
        st.stop()
st.session_state.setdefault("thread_id", "")
st.session_state.setdefault("run_error", "")

with st.sidebar:
    theme.sidebar_brand()
    icons = {"Dashboard": "dashboard", "Detailed report": "article",
             "Export": "download", "Setup": "settings"}
    page = st.radio("Navigation", list(icons),
                    format_func=lambda name: f":material/{icons[name]}: {name}")
    st.divider()
    st.caption(f"{'🟢' if settings.has_adzuna else '🔴'} Adzuna API: "
               f"{'configured' if settings.has_adzuna else 'not configured'}")
    st.caption(f"{'🟢' if settings.has_llm else '🟠'} LLM: "
               f"{settings.llm_model if settings.has_llm else 'not configured'}")
    if st.session_state.thread_id:
        st.caption(f"Thread: {st.session_state.thread_id[:8]}")

values = (
    get_values(st.session_state.graph, st.session_state.thread_id)
    if st.session_state.thread_id
    else {}
)
brief = (
    MarketBrief.model_validate(values["market_brief"])
    if values.get("market_brief") and not values.get("report_problems")
    else None
)


def request_form() -> None:
    with st.form("request"):
        st.subheader("Hiring request")
        left, right = st.columns(2)
        role = left.text_input("Job role", placeholder="Data Analyst")
        location = right.text_input("Location", placeholder="Bangalore")
        seniority = left.selectbox(
            "Seniority",
            ["", "Intern", "Junior", "Mid", "Senior", "Lead"],
            format_func=lambda v: v or "Not specified",
        )
        work_mode = right.selectbox(
            "Work mode", ["", "On-site", "Hybrid", "Remote"], format_func=lambda v: v or "Any"
        )
        currency = left.selectbox(
            "Currency",
            ["Local", "INR", "USD", "GBP", "EUR", "CAD", "AUD", "SGD"],
            help="Figures are reported in the market's own currency.",
        )
        extra = st.text_area(
            "Additional information (optional)",
            placeholder="e.g. fintech team, needs stakeholder-facing work",
        )
        submitted = st.form_submit_button(
            "Analyse market", type="primary", disabled=not settings.has_adzuna
        )
    if submitted:
        workflow.run(
            form={
                "role": role,
                "location": location,
                "seniority": seniority,
                "work_mode": work_mode,
                "currency": currency,
                "additional_info": extra,
            }
        )
        st.rerun()


def clarification_form(payload: dict) -> None:
    st.info("I need a little more detail before searching. The workflow is paused.")
    key = f"{st.session_state.thread_id}-{payload['round']}"
    with st.form(f"clarify-{key}"):
        answers = {
            q["field"]: st.text_input(components.safe(q["question"]), key=f"{key}-{q['field']}")
            for q in payload["questions"]
        }
        resumed = st.form_submit_button("Submit answers and continue", type="primary")
    if resumed:
        workflow.run(answers=answers)  # same thread_id, Command(resume=answers)
        st.rerun()


def dashboard_page() -> None:
    theme.hero()
    if not settings.has_adzuna:
        st.error(SETUP_HELP)
    if not settings.has_llm:
        st.warning(
            "No LLM configured. Rule-based parsing, planned searches and a templated "
            "summary will be used. See the Setup page."
        )
    paused = (
        pending_interrupt(st.session_state.graph, st.session_state.thread_id)
        if st.session_state.thread_id
        else None
    )
    if paused:  # shown above the request form so it cannot be missed
        clarification_form(paused)
    if brief and not paused:  # collapse the form so the results come first
        with st.expander("Start a new search", icon=":material/search:"):
            request_form()
    else:
        request_form()
    if st.session_state.run_error:
        st.error(st.session_state.run_error)
        if st.button("Continue from last checkpoint"):
            workflow.run()
            st.rerun()
    if not st.session_state.thread_id or paused:
        return
    if values.get("fatal_error"):
        st.error(values["fatal_error"])
    if brief:
        if values.get("errors"):
            st.warning("Completed with problems. See Run notes in the detailed report.")
        components.dashboard(brief)
    if values.get("search_plan") and not values.get("fatal_error"):
        st.subheader("Search progress")
        workflow.progress_counts(values)


def setup_page() -> None:
    theme.page_title("Setup")
    st.markdown(
        "1. Copy `.env.example` to `.env`.\n"
        "2. Get an Adzuna app ID and key at "
        "[developer.adzuna.com](https://developer.adzuna.com/).\n"
        "3. Set `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`.\n"
        "4. Set `LLM_PROVIDER` (gemini, openai or anthropic) and `LLM_API_KEY`.\n"
        "5. Restart the app and reload this page."
    )


if page == "Dashboard":
    dashboard_page()
elif page == "Setup":
    setup_page()
else:
    theme.page_title(page)
    if brief is None:
        st.info("No report yet. Run an analysis from the Dashboard.")
    elif page == "Detailed report":
        components.detailed_report(brief)
    else:
        components.exports(brief)