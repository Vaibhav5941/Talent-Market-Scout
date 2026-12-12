import dataclasses

from langgraph.checkpoint.memory import MemorySaver

from agent.graph import (REPORT_STEPS, SEARCH_STEPS, get_values, pending_interrupt,
                         stream_run)
from samples.synthetic_data import SyntheticJobClient
from services.adzuna_service import AdzunaAuthError, AdzunaError
from services.llm_service import LLMService
from tests.fakes import FakeChatModel


def run(graph, thread, **kwargs):
    updates = list(stream_run(graph, thread, **kwargs))
    return [node for update in updates for node in update]


def test_graph_has_all_nodes_and_memory_checkpointer(make_graph):
    graph = make_graph()
    assert set(SEARCH_STEPS + REPORT_STEPS) <= set(graph.get_graph().nodes)
    assert isinstance(graph.checkpointer, MemorySaver)


def test_clear_request_runs_without_clarification(make_graph):
    graph = make_graph()
    nodes = run(graph, "clear", form={"text": "Data Analyst, Bangalore"})
    values = get_values(graph, "clear")
    assert "clarify_request" not in nodes and "__interrupt__" not in nodes
    assert nodes[-1] == "export_report"
    assert values["country"] == "in"
    assert values["market_brief"]["data_source"] == "synthetic_fixture"


def test_ambiguous_request_interrupts_then_resumes_same_thread(make_graph):
    client = SyntheticJobClient()
    graph = make_graph(client)
    first = run(graph, "t1", form={"text": "Engineer, Texas"})
    payload = pending_interrupt(graph, "t1")
    assert "__interrupt__" in first and client.calls == []
    assert 1 <= len(payload["questions"]) <= 3
    assert "software, civil, mechanical" in payload["questions"][0]["question"]

    second = run(graph, "t1", answers={"role": "software", "location": "Austin"})
    values = get_values(graph, "t1")
    assert "intake_request" not in second  # resumed, not restarted
    assert second[0] == "clarify_request"
    assert pending_interrupt(graph, "t1") is None
    assert values["role"] == "Software Engineer" and values["location"] == "Austin"
    assert values["initial_request"] == "Engineer, Texas"
    assert values["clarification_answers"] == ["software", "Austin"]


def test_threads_are_isolated(make_graph):
    graph = make_graph()
    run(graph, "a", form={"text": "Engineer, Texas"})
    run(graph, "b", form={"text": "Data Analyst, Bangalore"})
    assert pending_interrupt(graph, "a") and not pending_interrupt(graph, "b")


def test_vague_answers_are_asked_again_then_assumption_disclosed(make_graph):
    graph = make_graph()
    run(graph, "v", form={"text": "Engineer, Texas"})
    run(graph, "v", answers={"role": "not sure"})
    assert pending_interrupt(graph, "v")["round"] == 2
    run(graph, "v", answers={"role": "any"})
    notes = get_values(graph, "v")["market_brief"]["run_notes"]
    assert any("stayed ambiguous" in a for a in notes["search_assumptions"])


def test_missing_location_cannot_be_guessed(make_graph):
    graph = make_graph()
    run(graph, "m", form={"role": "Data Analyst"})
    run(graph, "m", answers={"location": ""})
    run(graph, "m", answers={"location": ""})
    assert "required" in get_values(graph, "m")["fatal_error"]


def test_retry_limit_is_two_and_disclosed(make_graph):
    client = SyntheticJobClient(count=1)
    graph = make_graph(client)
    nodes = run(graph, "r", form={"text": "Data Analyst, Mysore"})
    brief = get_values(graph, "r")["market_brief"]
    assert nodes.count("broaden_search") == 2 and nodes.count("fetch_jobs") == 3
    assert brief["run_notes"]["retries"] == 2
    assert any("after 2 retries" in x for x in brief["run_notes"]["data_limitations"])
    assert {c["where"] for c in client.calls} == {"Mysore", "Karnataka"}


def test_empty_results_still_produce_honest_report(make_graph):
    graph = make_graph(SyntheticJobClient(count=0))
    run(graph, "e", form={"text": "Quantum Basket Weaver, Mysore"})
    brief = get_values(graph, "e")["market_brief"]
    assert brief["run_notes"]["unique_postings_analysed"] == 0
    assert all(i["confidence"] == "Low" for i in brief["demand"] + brief["skills"])
    assert "Not enough" in brief["recommendations"]["suggested_salary_band"]


class FailingClient(SyntheticJobClient):
    def __init__(self, error):
        super().__init__()
        self.error = error

    def search(self, *args, **kwargs):
        raise self.error


def test_api_failure_stops_without_broadening_or_report(make_graph):
    for error in (AdzunaAuthError("bad key"), AdzunaError("timed out")):
        graph = make_graph(FailingClient(error))
        nodes = run(graph, str(error), form={"text": "Data Analyst, Bangalore"})
        values = get_values(graph, str(error))
        assert "broaden_search" not in nodes and not values.get("market_brief")
        assert values["fatal_error"]


def test_model_chooses_tool_calls_but_cannot_change_location(make_graph):
    model = FakeChatModel(tool_calls=[{"keyword": "Analytics Analyst", "country": "us",
                                       "location": "Delhi", "max_pages": 99}])
    client = SyntheticJobClient()
    graph = make_graph(client, llm=LLMService(model))
    run(graph, "llm", form={"text": "Data Analyst, Bangalore"})
    assert model.bound_tools[0].name == "search_jobs"
    assert client.calls[0] == {"keyword": "Analytics Analyst", "country": "in",
                               "where": "Bangalore", "max_pages": 3}
    assert client.calls[1]["keyword"] == "Data Analyst"  # requested title is guaranteed
    assert any("Model searched" in x for x in get_values(graph, "llm")["run_notes"])


def test_llm_failure_falls_back(make_graph):
    boom = RuntimeError("down")
    model = FakeChatModel(fail_tools=True, structured_outputs={
        "Summary": boom, "SkillVocabulary": boom, "HiringRequest": boom})
    graph = make_graph(llm=LLMService(model))
    run(graph, "f", form={"text": "Data Analyst, Bangalore"})
    values = get_values(graph, "f")
    assert values["market_brief"]["summary"].startswith("The search found")
    assert any("tool-calling failed" in e for e in values["errors"])


def test_retry_setting_cannot_loop_forever(make_graph, settings):
    config = dataclasses.replace(settings, min_postings=10_000)
    graph = make_graph(config=config)
    assert run(graph, "x", form={"text": "Data Analyst, Pune"}).count("fetch_jobs") == 3


def test_continue_from_checkpoint_after_a_crash(make_graph, monkeypatch):
    from services import market_analyzer
    real = market_analyzer.analyse_skills

    def crash(*args, **kwargs):
        raise RuntimeError("simulated crash")

    client = SyntheticJobClient()
    graph = make_graph(client)
    monkeypatch.setattr(market_analyzer, "analyse_skills", crash)
    try:
        run(graph, "c", form={"text": "Data Analyst, Bangalore"})
    except RuntimeError:
        pass
    calls = len(client.calls)
    monkeypatch.setattr(market_analyzer, "analyse_skills", real)
    nodes = run(graph, "c")
    assert nodes[0] == "analyse_skills" and nodes[-1] == "export_report"
    assert len(client.calls) == calls  # earlier steps were not repeated


def test_whole_state_answer_keeps_the_state(make_graph):
    graph = make_graph()
    run(graph, "w", form={"text": "Engineer, Texas"})
    run(graph, "w", answers={"role": "civil", "location": "the whole state"})
    values = get_values(graph, "w")
    assert values["location"] == "Texas" and values["role"] == "Civil Engineer"
