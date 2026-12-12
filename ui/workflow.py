"""Run or resume the graph from the UI, showing progress as nodes finish."""
from __future__ import annotations

import logging
import uuid

import streamlit as st

from agent.graph import get_values, pending_interrupt, stream_run

logger = logging.getLogger(__name__)

STEP_LABELS = {
    "intake_request": "Understood the request",
    "validate_request": "Checked for missing details",
    "clarify_request": "Applied your answers",
    "plan_search": "Planned the search",
    "fetch_jobs": "Fetched job postings",
    "deduplicate_jobs": "Removed duplicates and irrelevant postings",
    "evaluate_posting_count": "Checked whether there is enough evidence",
    "broaden_search": "Broadening the search",
    "analyse_demand": "Analysed demand",
    "analyse_compensation": "Analysed compensation",
    "analyse_skills": "Analysed skills",
    "generate_market_brief": "Generated the market brief",
    "validate_report": "Validated the report",
    "export_report": "Exported JSON and Markdown",
}


def progress_counts(values: dict) -> None:
    first, second, third = st.columns(3)
    first.metric("Jobs retrieved", len(values.get("job_postings", [])), border=True)
    second.metric("Unique relevant", len(values.get("unique_postings", [])), border=True)
    third.metric("Retries", f"{values.get('retry_count', 0)} of 2", border=True)


def run(form: dict | None = None, answers: dict | None = None) -> None:
    """``form`` starts a new thread; ``answers`` or neither continues the current one."""
    graph = st.session_state.graph
    if form is not None:
        st.session_state.thread_id = str(uuid.uuid4())
    thread_id = st.session_state.thread_id
    st.session_state.run_error = ""
    with st.status("Working...", expanded=True) as status:
        counts = st.empty()
        try:
            for update in stream_run(graph, thread_id, form=form, answers=answers):
                for node in update:
                    if node == "__interrupt__":
                        st.write("Paused: waiting for your answer")
                        continue
                    status.update(label=STEP_LABELS.get(node, node))
                    st.write(STEP_LABELS.get(node, node))
                with counts.container():
                    progress_counts(get_values(graph, thread_id))
        except Exception as exc:  # last line of defence for the UI
            logger.exception("Workflow failed")
            st.session_state.run_error = (
                f"The workflow stopped unexpectedly ({type(exc).__name__}). "
                "Progress is checkpointed, so you can continue from the last step.")
            status.update(label="Stopped", state="error")
            return
        paused = pending_interrupt(graph, thread_id)
        status.update(label="Waiting for clarification" if paused else "Finished",
                      state="complete", expanded=False)
