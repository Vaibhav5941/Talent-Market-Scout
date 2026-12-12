"""Schema of a normalized job posting."""
from __future__ import annotations

from pydantic import BaseModel


class JobPosting(BaseModel):
    """One posting exactly as returned by the jobs API, lightly cleaned."""

    id: str
    title: str
    company: str = ""
    location: str = ""
    location_area: list[str] = []
    description: str = ""
    url: str = ""
    created: str = ""
    salary_min: float | None = None
    salary_max: float | None = None
    salary_is_predicted: bool = False
    contract_type: str = ""
    contract_time: str = ""
    source: str = "adzuna"
    search_keyword: str = ""
