"""Schemas for the hiring request and search plan."""
from __future__ import annotations

from pydantic import BaseModel, Field


class HiringRequest(BaseModel):
    """What the user wants to hire. Empty strings mean "not stated"."""

    role: str = Field("", description="Job title, e.g. 'Data Analyst'")
    location: str = Field("", description="City, state or country")
    seniority: str = Field("", description="Intern, Junior, Mid, Senior or Lead")
    work_mode: str = Field("", description="On-site, Hybrid or Remote")
    currency: str = Field("", description="ISO currency code requested by the user")


class SearchPlan(BaseModel):
    """Parameters that drive one round of job searching."""

    titles: list[str]
    country: str
    where: str = ""
    requested_location: str = ""
    distance_km: int | None = None
    max_pages: int = 3
    broadening_level: int = 0
    assumptions: list[str] = Field(default_factory=list)
