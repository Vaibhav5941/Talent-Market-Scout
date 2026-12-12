"""StateGraph wiring plus small helpers to start and resume a thread.

START -> intake -> validate -+-> clarify (interrupt) -> validate
                             +-> plan -> fetch -> deduplicate -> evaluate -+-> broaden -> fetch
                                                                           +-> demand -> pay
   -> skills -> brief -> check -+-> export -> END
                                +-> brief (one retry)
"""
from __future__ import annotations

from typing import Any, Iterator

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from agent import routing
from agent.nodes import SearchNodes
from agent.report_nodes import ReportNodes
from agent.state import ScoutState
from config.settings import Settings
from services.adzuna_service import AdzunaService
from services.llm_service import LLMService, create_chat_model

SEARCH_STEPS = ["intake_request", "validate_request", "clarify_request", "plan_search",
                "fetch_jobs", "deduplicate_jobs", "evaluate_posting_count", "broaden_search"]
REPORT_STEPS = ["analyse_demand", "analyse_compensation", "analyse_skills",
                "generate_market_brief", "validate_report", "export_report"]


def build_graph(settings: Settings, client: Any = None, llm: LLMService | None = None,
                checkpointer: Any = None) -> Any:
    """Compile the workflow. ``client`` and ``llm`` can be injected for tests."""
    client = client or AdzunaService(settings)
    llm = llm if llm is not None else LLMService(create_chat_model(settings))
    search, report = SearchNodes(settings, client, llm), ReportNodes(settings, client, llm)

    graph = StateGraph(ScoutState)
    for name in SEARCH_STEPS:
        graph.add_node(name, getattr(search, name))
    for name in REPORT_STEPS:
        graph.add_node(name, getattr(report, name))

    graph.add_edge(START, "intake_request")
    graph.add_edge("intake_request", "validate_request")
    graph.add_conditional_edges("validate_request", routing.route_after_validation)
    graph.add_edge("clarify_request", "validate_request")
    graph.add_edge("plan_search", "fetch_jobs")
    graph.add_conditional_edges("fetch_jobs", routing.route_after_fetch)
    graph.add_edge("deduplicate_jobs", "evaluate_posting_count")
    graph.add_conditional_edges("evaluate_posting_count",
                                routing.make_count_router(settings.max_retries))
    graph.add_edge("broaden_search", "fetch_jobs")
    for source, target in zip(REPORT_STEPS[:4], REPORT_STEPS[1:5]):
        graph.add_edge(source, target)
    graph.add_conditional_edges("validate_report", routing.route_after_report_check)
    graph.add_edge("export_report", END)
    return graph.compile(checkpointer=checkpointer or MemorySaver())


def thread_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": 60}


def stream_run(graph: Any, thread_id: str, form: dict | None = None,
               answers: Any = None) -> Iterator[dict]:
    """Start (``form``), resume a pause (``answers``), or, with neither, continue
    from the last checkpoint after a crash."""
    if form is not None:
        payload: Any = {"form": form}
    else:
        payload = None if answers is None else Command(resume=answers)
    yield from graph.stream(payload, thread_config(thread_id), stream_mode="updates")


def pending_interrupt(graph: Any, thread_id: str) -> dict | None:
    """The interrupt payload if this thread is paused, else None."""
    snapshot = graph.get_state(thread_config(thread_id))
    for task in snapshot.tasks:
        if task.interrupts:
            return task.interrupts[0].value
    return None


def get_values(graph: Any, thread_id: str) -> dict:
    return graph.get_state(thread_config(thread_id)).values
