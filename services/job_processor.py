"""Deduplication, relevance filtering and demand statistics."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from utils.deduplication import deduplicate
from utils.normalization import core_role, seniority_conflicts, title_matches


def process_postings(raw: list[dict], role: str, titles: list[str],
                     seniority: str = "") -> tuple[list[dict], dict[str, int]]:
    """Deduplicate, then keep postings whose title matches the role or a variant."""
    unique, duplicates = deduplicate(raw)
    candidates = [core_role(t) for t in [role, *titles] if core_role(t)]
    relevant = [job for job in unique
                if title_matches(job["title"], candidates)
                and not seniority_conflicts(job["title"], seniority)]
    return relevant, {"retrieved": len(raw), "duplicates_removed": duplicates,
                      "irrelevant_removed": len(unique) - len(relevant),
                      "unique_relevant": len(relevant)}


def _age_days(created: str, now: datetime) -> int | None:
    try:
        posted = datetime.fromisoformat(created.replace("Z", "+00:00"))
    except ValueError:
        return None
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=timezone.utc)
    return max(0, (now - posted).days)


def analyse_demand(postings: list[dict], requested_location: str = "",
                   now: datetime | None = None) -> dict:
    """Volume, recency, employers and distribution of the analysed postings."""
    now = now or datetime.now(timezone.utc)
    ages = [_age_days(p.get("created", ""), now) for p in postings]
    known_ages = [a for a in ages if a is not None]
    recency = {
        "0-7 days": sum(a <= 7 for a in known_ages),
        "8-30 days": sum(7 < a <= 30 for a in known_ages),
        "31+ days": sum(a > 30 for a in known_ages),
        "unknown": len(ages) - len(known_ages),
    }
    employers = Counter(p["company"] for p in postings if p.get("company"))
    locations = Counter(p["location"] for p in postings if p.get("location"))
    titles = Counter(p["title"] for p in postings)
    contracts = Counter(p.get("contract_time") or "not stated" for p in postings)
    wanted = requested_location.lower()
    aliases = {wanted, "bengaluru" if wanted == "bangalore" else wanted}
    in_requested = sum(
        any(a in f"{p.get('location', '')} {' '.join(p.get('location_area', []))}".lower()
            for a in aliases) for p in postings) if wanted else len(postings)
    return {
        "total_postings": len(postings),
        "dated_postings": len(known_ages),
        "recency": recency,
        "distinct_employers": len(employers),
        "postings_with_employer": sum(employers.values()),
        "top_employers": [[n, c] for n, c in employers.most_common(10)],
        "top_locations": [[n, c] for n, c in locations.most_common(8)],
        "top_titles": [[n, c] for n, c in titles.most_common(8)],
        "contract_time": dict(contracts),
        "in_requested_location": in_requested,
        "remote_mentions": sum(
            "remote" in f"{p['title']} {p.get('description', '')}".lower() for p in postings),
    }
