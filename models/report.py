"""Pydantic models for the final, validated market brief."""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

Confidence = Literal["High", "Medium", "Low"]
Outlook = Literal["Favourable", "Competitive", "Hard to fill"]


def split_sentences(text: str) -> list[str]:
    """Split on terminal punctuation followed by whitespace (decimals stay intact)."""
    return [part for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part]


class Insight(BaseModel):
    """A single evidence-backed finding."""

    finding: str = Field(min_length=3)
    confidence: Confidence
    evidence_count: int = Field(ge=0)
    justification: str = Field(min_length=3)


class Recommendations(BaseModel):
    suggested_job_title: str = Field(min_length=2)
    suggested_salary_band: str = Field(min_length=3)
    top_skills: list[str]
    confidence: Confidence
    evidence_count: int = Field(ge=0)
    justification: str


class RunNotes(BaseModel):
    initial_request: str
    clarification_questions: list[str]
    clarification_answers: list[str]
    search_assumptions: list[str]
    postings_retrieved: int = Field(ge=0)
    unique_postings_analysed: int = Field(ge=0)
    retries: int = Field(ge=0, le=2)
    data_limitations: list[str]
    search_log: list[str] = []


class MarketBrief(BaseModel):
    """The complete report. JSON and Markdown exports are both rendered from this."""

    title: str
    generated_at: str
    data_source: Literal["adzuna_live", "synthetic_fixture"]
    summary: str
    demand: list[Insight] = Field(min_length=1)
    compensation: list[Insight] = Field(min_length=1)
    skills: list[Insight] = Field(min_length=1)
    recommendations: Recommendations
    hiring_outlook: Outlook
    outlook_explanation: str
    run_notes: RunNotes
    metrics: dict[str, Any] = {}
    references: list[dict[str, str]] = []

    @field_validator("summary")
    @classmethod
    def summary_length(cls, value: str) -> str:
        if not 2 <= len(split_sentences(value)) <= 3:
            raise ValueError("summary must be 2-3 sentences")
        return value.strip()

    @field_validator("outlook_explanation")
    @classmethod
    def one_line(cls, value: str) -> str:
        value = value.strip()
        if not value or "\n" in value:
            raise ValueError("outlook explanation must be a single non-empty line")
        return value
