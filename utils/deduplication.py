"""Duplicate removal that keeps references to every original posting."""
from __future__ import annotations

import hashlib

from utils.normalization import normalize_company, normalize_key


def _keys(job: dict) -> list[str]:
    keys = []
    if job.get("id"):
        keys.append(f"id:{job['id']}")
    if job.get("url"):
        keys.append(f"url:{job['url'].split('?')[0]}")
    title = normalize_key(job.get("title", ""))
    company = normalize_company(job.get("company", ""))
    location = normalize_key(job.get("location", ""))
    if company:
        keys.append(f"tcl:{title}|{company}|{location}")
    elif job.get("description"):
        # Unknown employer: only merge when the text is identical too.
        digest = hashlib.sha1(normalize_key(job["description"]).encode()).hexdigest()
        keys.append(f"tld:{title}|{location}|{digest}")
    return keys


def deduplicate(postings: list[dict]) -> tuple[list[dict], int]:
    """Return unique postings (first occurrence wins) and the number removed.

    Each kept posting lists the URLs of merged copies under ``duplicate_urls``.
    """
    index: dict[str, int] = {}
    unique: list[dict] = []
    for job in postings:
        keys = _keys(job)
        match = next((index[k] for k in keys if k in index), None)
        if match is None:
            match = len(unique)
            unique.append({**job, "duplicate_urls": []})
        else:
            kept = unique[match]
            url = job.get("url")
            if url and url != kept.get("url") and url not in kept["duplicate_urls"]:
                kept["duplicate_urls"].append(url)
        for key in keys:
            index.setdefault(key, match)
    return unique, len(postings) - len(unique)
