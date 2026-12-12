"""Shared fixtures. Everything external is faked; all data here is SYNTHETIC."""
from __future__ import annotations

import pytest

from agent.graph import build_graph
from config.settings import Settings
from samples.synthetic_data import SyntheticJobClient
from services.llm_service import LLMService


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(adzuna_app_id="test-id", adzuna_app_key="test-secret", output_dir=tmp_path)


@pytest.fixture
def make_graph(settings):
    def factory(client=None, llm=None, config=None):
        client = client or SyntheticJobClient()
        return build_graph(config or settings, client=client, llm=llm or LLMService(None))
    return factory


def job(number: int, **overrides) -> dict:
    """A synthetic normalized posting."""
    base = {"id": f"t{number}", "title": "Data Analyst", "company": f"Synthetic Co {number}",
            "location": "Bangalore", "location_area": [], "description": "SQL and Python",
            "url": f"https://example.invalid/{number}", "created": "", "salary_min": None,
            "salary_max": None, "salary_is_predicted": False, "contract_time": ""}
    return {**base, **overrides}
