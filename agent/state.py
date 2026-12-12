"""Typed LangGraph state. Only plain JSON-like values, so any checkpointer works."""
from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


def merge_dicts(left: dict | None, right: dict | None) -> dict:
    """Reducer that lets each analysis node add its own section."""
    return {**(left or {}), **(right or {})}


class ScoutState(TypedDict, total=False):
    # request
    form: dict[str, str]
    initial_request: str
    role: str
    location: str
    seniority: str
    work_mode: str
    currency: str
    country: str
    # human in the loop
    pending_questions: list[dict[str, str]]
    clarification_questions: list[str]
    clarification_answers: list[str]
    clarification_rounds: int
    # search
    search_plan: dict[str, Any]
    job_postings: list[dict]
    unique_postings: list[dict]
    processing_stats: dict[str, int]
    total_available: int
    retry_count: int
    minimum_required_postings: int
    # output
    analysis_results: Annotated[dict, merge_dicts]
    market_brief: dict[str, Any]
    report_attempts: int
    report_problems: list[str]
    export_paths: dict[str, str]
    # diagnostics (append-only)
    assumptions: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    run_notes: Annotated[list[str], operator.add]
    fatal_error: str
