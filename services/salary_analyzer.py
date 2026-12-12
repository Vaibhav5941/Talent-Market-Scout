"""Salary statistics. Pay periods are never converted into one another.

Rules (documented in README):
* Adzuna "predicted" salaries are estimates, so they are excluded from all
  employer-disclosed statistics and only counted.
* A figure at or above the country's annual floor is treated as annual (Adzuna's
  convention). Below the floor it is hourly/daily/monthly only if the posting text
  says so; otherwise the period is "unknown" and the figure is excluded.
* The point value of a posting is the midpoint of its stated range.
"""
from __future__ import annotations

import re

import numpy as np

ANNUAL_FLOOR = {
    "in": 100_000, "us": 15_000, "gb": 12_000, "ca": 20_000, "au": 25_000, "nz": 25_000,
    "de": 12_000, "fr": 12_000, "nl": 12_000, "at": 12_000, "be": 12_000, "it": 10_000,
    "es": 10_000, "ch": 30_000, "sg": 15_000, "za": 60_000, "pl": 30_000, "br": 15_000,
    "mx": 60_000,
}
PERIOD_PATTERNS = {
    "hourly": r"\bper hour\b|\bhourly\b|/\s?hour\b|/\s?hr\b|\ban hour\b",
    "daily": r"\bper day\b|\bday rate\b|/\s?day\b",
    "monthly": r"\bper month\b|\bmonthly (salary|pay|stipend|ctc)\b|/\s?month\b|\bp\.?m\.(?!\w)",
}
MIN_FOR_PERCENTILES = 4


def classify_period(job: dict, country: str, value: float) -> str:
    if value >= ANNUAL_FLOOR.get(country, 10_000):
        return "annual"
    text = f"{job.get('title', '')} {job.get('description', '')}".lower()
    for period, pattern in PERIOD_PATTERNS.items():
        if re.search(pattern, text):
            return period
    return "unknown"


def _stats(rows: list[tuple[float, float]]) -> dict:
    mids = np.array([(low + high) / 2 for low, high in rows], dtype=float)
    enough = len(rows) >= MIN_FOR_PERCENTILES
    return {
        "count": len(rows),
        "min": float(min(low for low, _ in rows)),
        "max": float(max(high for _, high in rows)),
        "median": float(np.median(mids)),
        "p25": float(np.percentile(mids, 25)) if enough else None,
        "p75": float(np.percentile(mids, 75)) if enough else None,
    }


def analyse_salaries(postings: list[dict], country: str, currency: str) -> dict:
    """Summarise employer-stated salaries, separated by pay period."""
    buckets: dict[str, list[tuple[float, float]]] = {}
    disclosed = predicted = 0
    for job in postings:
        low, high = job.get("salary_min"), job.get("salary_max")
        if not (low or high):
            continue
        if job.get("salary_is_predicted"):
            predicted += 1
            continue
        disclosed += 1
        low, high = low or high, high or low
        low, high = sorted((float(low), float(high)))
        buckets.setdefault(classify_period(job, country, (low + high) / 2), []).append((low, high))
    total = len(postings)
    return {
        "currency": currency,
        "total_postings": total,
        "disclosed_count": disclosed,
        "disclosure_rate": round(100 * disclosed / total, 1) if total else 0.0,
        "predicted_excluded": predicted,
        "unknown_period_excluded": len(buckets.get("unknown", [])),
        "periods": {name: _stats(rows) for name, rows in buckets.items() if name != "unknown"},
    }
