"""Conditional edge functions. Each one is a pure look at the state."""

from __future__ import annotations

from typing import Literal

from langgraph.graph import END

from agent.state import ScoutState


def route_after_validation(
    state: ScoutState,
) -> Literal["clarify_request", "plan_search", "__end__"]:
    if state.get("fatal_error"):
        return END
    return "clarify_request" if state.get("pending_questions") else "plan_search"


def route_after_fetch(state: ScoutState) -> Literal["deduplicate_jobs", "__end__"]:
    """An API failure ends the run; it is never treated as an empty market."""
    return END if state.get("fatal_error") else "deduplicate_jobs"


def make_count_router(max_retries: int):
    def route_after_count(state: ScoutState) -> Literal["broaden_search", "analyse_demand"]:
        enough = len(state.get("unique_postings", [])) >= state["minimum_required_postings"]
        if enough or state.get("retry_count", 0) >= max_retries:
            return "analyse_demand"
        return "broaden_search"

    return route_after_count


def route_after_report_check(
    state: ScoutState,
) -> Literal["export_report", "generate_market_brief", "__end__"]:
    if not state.get("report_problems"):
        return "export_report"
    return "generate_market_brief" if state.get("report_attempts", 0) < 2 else END
