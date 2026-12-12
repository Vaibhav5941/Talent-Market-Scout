import pytest
import requests
from pydantic import ValidationError

from agent.tools import make_search_tool
from config.settings import Settings
from samples.synthetic_data import SyntheticJobClient
from services.adzuna_service import (AdzunaAuthError, AdzunaConfigError, AdzunaError,
                                     AdzunaRateLimitError, AdzunaService)


class Response:
    def __init__(self, status=200, payload=None, headers=None):
        self.status_code, self.payload, self.headers = status, payload, headers or {}

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class Session:
    def __init__(self, *responses):
        self.responses, self.requests = list(responses), []

    def get(self, url, params, timeout):
        self.requests.append((url, params, timeout))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def record(number):
    return {"id": number, "title": "<strong>Data</strong> Analyst",
            "company": {"display_name": "Synthetic Co"}, "salary_min": 500000,
            "location": {"display_name": "Bangalore", "area": ["India"]},
            "redirect_url": f"https://example.invalid/{number}", "salary_is_predicted": "1"}


def page(*ids, count=3):
    return Response(payload={"count": count, "results": [record(i) for i in ids]})


def service(*responses, per_page=2):
    session = Session(*responses)
    config = Settings(adzuna_app_id="id", adzuna_app_key="TOPSECRET", results_per_page=per_page)
    return AdzunaService(config, session=session, sleep=lambda _: None), session


def test_pagination_auth_and_parsing():
    client, session = service(page(1, 2), page(3))
    result = client.search("data analyst", "in", "Bangalore", max_pages=5)
    assert [j["id"] for j in result["jobs"]] == ["1", "2", "3"]
    assert result["pages_fetched"] == 2 and result["total_available"] == 3
    url, params, timeout = session.requests[1]
    assert url.endswith("/in/search/2") and params["app_key"] == "TOPSECRET" and timeout > 0
    first = result["jobs"][0]
    assert first["title"] == "Data Analyst" and first["salary_is_predicted"] is True


@pytest.mark.parametrize("responses, error", [
    ([Response(401)], AdzunaAuthError),
    ([Response(429, headers={"Retry-After": "1"})] * 3, AdzunaRateLimitError),
    ([requests.Timeout()] * 3, AdzunaError),
    ([Response(503)] * 3, AdzunaError),
    ([Response(400)], AdzunaError),
    ([Response(200, ValueError("html"))], AdzunaError),
])
def test_http_failures(responses, error):
    client, _ = service(*responses)
    with pytest.raises(error):
        client.search("analyst", "in")


def test_transient_error_is_retried():
    client, _ = service(Response(503), page(1))
    assert len(client.search("analyst", "in")["jobs"]) == 1


def test_later_page_failure_keeps_partial_results():
    client, _ = service(page(1, 2), Response(429), Response(429), Response(429))
    result = client.search("analyst", "in", max_pages=2)
    assert len(result["jobs"]) == 2 and "429" in result["warnings"][0]


def test_errors_never_leak_keys():
    client, _ = service(*[requests.ConnectionError("url?app_key=TOPSECRET")] * 3)
    with pytest.raises(AdzunaError) as info:
        client.search("analyst", "in")
    assert "TOPSECRET" not in str(info.value)
    assert "TOPSECRET" not in repr(client.settings)


def test_missing_credentials():
    with pytest.raises(AdzunaConfigError, match="developer.adzuna.com"):
        AdzunaService(Settings()).search("analyst", "in")


@pytest.mark.parametrize("args", [
    {"keyword": " ", "country": "in"}, {"keyword": "analyst", "country": "xx"},
    {"keyword": "analyst", "country": "in", "max_pages": 50},
])
def test_search_tool_validates_arguments(args):
    with pytest.raises(ValidationError):
        make_search_tool(SyntheticJobClient()).invoke(args)


def test_search_tool_returns_summary_and_artifact():
    tool = make_search_tool(SyntheticJobClient(count=3))
    message = tool.invoke({"name": "search_jobs", "id": "1", "type": "tool_call",
                           "args": {"keyword": "data analyst", "country": "IN"}})
    assert "Fetched 5 postings" in message.content and len(message.artifact["jobs"]) == 5
