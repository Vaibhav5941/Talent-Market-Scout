"""SYNTHETIC TEST DATA. Invented postings for tests and offline demonstrations.

Nothing here is real market information. Employers are called "Synthetic ..." and
URLs use the reserved ``.invalid`` domain.
"""
from __future__ import annotations

import random
import zlib
from datetime import datetime, timedelta, timezone

from models.job import JobPosting

EMPLOYERS = [f"Synthetic {name} Ltd" for name in
             ("Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta", "Iota",
              "Kappa")]
SKILLS = {
    "analyst": ["SQL", "Excel", "Power BI", "Python", "Tableau", "statistics"],
    "engineer": ["Python", "Java", "AWS", "Docker", "Git", "PostgreSQL", "Postgres"],
}
SOFT = ["communication", "problem solving", "teamwork", "attention to detail"]
BASE_SALARY = {"in": 900_000, "us": 100_000}


class SyntheticJobClient:
    """Same ``search`` interface as ``AdzunaService``; deterministic output."""

    source_label = "synthetic_fixture"

    def __init__(self, count: int = 40) -> None:
        self.count = count
        self.calls: list[dict] = []

    def search(self, keyword: str, country: str, where: str = "", max_pages: int = 1,
               distance_km: int | None = None) -> dict:
        self.calls.append({"keyword": keyword, "country": country, "where": where,
                           "max_pages": max_pages})
        seed = zlib.crc32(f"{keyword.lower()}|{country}|{where}".encode())
        rng = random.Random(seed)
        pool = SKILLS["analyst" if "analyst" in keyword.lower() else "engineer"]
        base = BASE_SALARY.get(country, 60_000)
        jobs = []
        for index in range(self.count):
            low = round(base * rng.uniform(0.7, 1.4), -3)
            stated = index % 3 == 0
            created = datetime.now(timezone.utc) - timedelta(days=rng.randint(0, 45))
            skills = rng.sample(pool, 3) + rng.sample(SOFT, 1)
            jobs.append(JobPosting(
                id=f"synthetic-{seed}-{index}",
                title=keyword.title(),
                company=rng.choice(EMPLOYERS),
                location=f"{where or country.upper()} (synthetic area {index % 3 + 1})",
                location_area=[where] if where else [],
                description=f"Synthetic posting. Requires {', '.join(skills)}.",
                url=f"https://example.invalid/job/{seed}-{index}",
                created=created.isoformat(),
                salary_min=low if stated else None,
                salary_max=round(low * 1.25, -3) if stated else None,
                source="synthetic", search_keyword=keyword,
            ).model_dump())
        if jobs:  # one repeat and one irrelevant record to exercise filtering
            jobs.append(dict(jobs[0]))
            jobs.append({**jobs[0], "id": f"noise-{seed}", "title": "Delivery Driver",
                         "url": f"https://example.invalid/job/noise-{seed}"})
        return {"jobs": jobs, "total_available": len(jobs), "pages_fetched": 1, "warnings": []}
