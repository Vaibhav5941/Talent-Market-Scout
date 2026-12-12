"""LangChain tool that exposes the jobs API to the model."""
from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field, field_validator

from utils.normalization import SUPPORTED_COUNTRIES


class SearchJobsInput(BaseModel):
    """Validated arguments for ``search_jobs``."""

    keyword: str = Field(min_length=2, max_length=80, description="Job title to search for")
    country: str = Field(description="Two-letter Adzuna country code, e.g. 'in' or 'us'")
    location: str = Field("", max_length=80, description="City or state; empty means nationwide")
    max_pages: int = Field(1, ge=1, le=5, description="Result pages to fetch (50 per page)")
    distance_km: int | None = Field(None, ge=1, le=200, description="Search radius")

    @field_validator("country")
    @classmethod
    def supported_country(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in SUPPORTED_COUNTRIES:
            raise ValueError(f"unsupported Adzuna country code: {value!r}")
        return value

    @field_validator("keyword")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if len(value.strip()) < 2:
            raise ValueError("keyword must not be blank")
        return value.strip()


def make_search_tool(client: Any) -> BaseTool:
    """Bind ``search_jobs`` to a job client (real Adzuna, or a test double)."""

    @tool("search_jobs", args_schema=SearchJobsInput, response_format="content_and_artifact")
    def search_jobs(keyword: str, country: str, location: str = "", max_pages: int = 1,
                    distance_km: int | None = None) -> tuple[str, dict]:
        """Search real job postings on Adzuna by title keyword, country and location."""
        result = client.search(keyword, country, where=location, max_pages=max_pages,
                               distance_km=distance_km)
        titles = [job["title"] for job in result["jobs"][:8]]
        summary = (f"Fetched {len(result['jobs'])} postings for '{keyword}' "
                   f"(Adzuna total: {result['total_available']}). Sample titles: {titles}")
        return summary, result

    return search_jobs
