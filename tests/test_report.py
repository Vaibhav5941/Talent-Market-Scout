import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from agent.graph import get_values, stream_run
from models.report import MarketBrief
from services.llm_service import LLMService, Summary
from services.market_analyzer import confidence, hiring_outlook, numbers_supported
from tests.fakes import FakeChatModel
from utils.export import to_markdown


@pytest.fixture
def brief_and_paths(make_graph):
    graph = make_graph()
    list(stream_run(graph, "r", form={"text": "Data Analyst, Bangalore", "currency": "USD"}))
    values = get_values(graph, "r")
    return MarketBrief.model_validate(values["market_brief"]), values["export_paths"]


def test_exports_match_the_validated_report(brief_and_paths):
    brief, paths = brief_and_paths
    data = json.loads(Path(paths["json"]).read_text())
    text = Path(paths["markdown"]).read_text()
    assert MarketBrief.model_validate(data) == brief
    for heading in ("Summary", "Demand", "Compensation", "Skills", "Recommendations",
                    "Hiring outlook", "Run notes"):
        assert heading in text
    assert "SYNTHETIC TEST DATA" in text and text == to_markdown(brief)


def test_currency_is_not_converted(brief_and_paths):
    brief, _ = brief_and_paths
    assert brief.metrics["salary"]["currency"] == "INR"
    assert any("no exchange-rate conversion" in x for x in brief.run_notes.data_limitations)


@pytest.mark.parametrize("field, value", [
    ("hiring_outlook", "Great"), ("summary", "One sentence only."),
    ("outlook_explanation", "two\nlines"), ("demand", []),
])
def test_pydantic_rejects_invalid_reports(brief_and_paths, field, value):
    data = brief_and_paths[0].model_dump()
    data[field] = value
    with pytest.raises(ValidationError):
        MarketBrief.model_validate(data)


@pytest.mark.parametrize("summary, accepted", [
    ("Demand is visible. Skills are clear.", True),
    ("There are 9999 openings. Skills are clear.", False),
    ("Just one sentence.", False),
])
def test_llm_summary_is_checked(make_graph, summary, accepted):
    model = FakeChatModel(structured_outputs={"Summary": Summary(summary=summary)})
    graph = make_graph(llm=LLMService(model))
    list(stream_run(graph, "s", form={"text": "Data Analyst, Bangalore"}))
    result = get_values(graph, "s")["market_brief"]["summary"]
    assert (result == summary) is accepted


def test_failed_validation_retries_once_then_stops(make_graph, monkeypatch):
    monkeypatch.setattr("services.market_analyzer.check_report", lambda brief: ["broken"])
    graph = make_graph()
    nodes = [n for u in stream_run(graph, "bad", form={"text": "Data Analyst, Pune"}) for n in u]
    assert nodes.count("generate_market_brief") == 2 and "export_report" not in nodes
    assert "validation failed" in get_values(graph, "bad")["fatal_error"]


def test_confidence_and_outlook_rules():
    assert confidence(30) == "High" and confidence(29) == "Medium" and confidence(9) == "Low"
    assert confidence(50, consistent=False) == "Medium"
    assert confidence(50, cap="Medium") == "Medium"
    base = {"dated_postings": 20, "recency": {"31+ days": 0}, "distinct_employers": 5}
    assert hiring_outlook({**base, "total_postings": 20})[0] == "Favourable"
    assert hiring_outlook({**base, "total_postings": 80})[0] == "Competitive"
    assert hiring_outlook({**base, "total_postings": 5})[0] == "Hard to fill"
    assert numbers_supported("median 1,200", '{"m": 1200}')
