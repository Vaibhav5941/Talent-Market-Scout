"""Text, location, title and skill normalization helpers."""
from __future__ import annotations

import html
import re

SUPPORTED_COUNTRIES = {
    "gb": "GBP", "us": "USD", "at": "EUR", "au": "AUD", "be": "EUR", "br": "BRL",
    "ca": "CAD", "ch": "CHF", "de": "EUR", "es": "EUR", "fr": "EUR", "in": "INR",
    "it": "EUR", "mx": "MXN", "nl": "EUR", "nz": "NZD", "pl": "PLN", "sg": "SGD",
    "za": "ZAR",
}

COUNTRY_NAMES = {
    "india": "in", "united states": "us", "usa": "us", "us": "us",
    "united kingdom": "gb", "uk": "gb", "england": "gb", "canada": "ca",
    "australia": "au", "germany": "de", "france": "fr", "singapore": "sg",
    "netherlands": "nl", "new zealand": "nz", "south africa": "za", "poland": "pl",
    "italy": "it", "spain": "es", "brazil": "br", "mexico": "mx", "austria": "at",
    "belgium": "be", "switzerland": "ch",
}

# city -> (country code, wider region used when broadening)
CITIES = {
    "bangalore": ("in", "Karnataka"), "hyderabad": ("in", "Telangana"),
    "mumbai": ("in", "Maharashtra"), "pune": ("in", "Maharashtra"),
    "chennai": ("in", "Tamil Nadu"), "delhi": ("in", "Delhi"),
    "gurgaon": ("in", "Haryana"), "noida": ("in", "Uttar Pradesh"),
    "kolkata": ("in", "West Bengal"), "ahmedabad": ("in", "Gujarat"),
    "jaipur": ("in", "Rajasthan"), "kochi": ("in", "Kerala"),
    "indore": ("in", "Madhya Pradesh"), "mysore": ("in", "Karnataka"),
    "austin": ("us", "Texas"), "dallas": ("us", "Texas"), "houston": ("us", "Texas"),
    "san antonio": ("us", "Texas"), "new york": ("us", "New York"),
    "san francisco": ("us", "California"), "seattle": ("us", "Washington"),
    "boston": ("us", "Massachusetts"), "chicago": ("us", "Illinois"),
    "london": ("gb", "London"), "manchester": ("gb", "North West England"),
    "toronto": ("ca", "Ontario"), "vancouver": ("ca", "British Columbia"),
    "sydney": ("au", "New South Wales"), "melbourne": ("au", "Victoria"),
    "berlin": ("de", "Berlin"), "munich": ("de", "Bayern"), "paris": ("fr", "Ile-de-France"),
}

STATES = {
    **{s: "in" for s in ("karnataka", "telangana", "maharashtra", "tamil nadu", "kerala",
                         "gujarat", "rajasthan", "haryana", "uttar pradesh", "west bengal",
                         "madhya pradesh", "punjab", "andhra pradesh", "odisha", "bihar")},
    **{s: "us" for s in ("texas", "california", "new york state", "washington", "florida",
                         "illinois", "massachusetts", "georgia", "ohio", "colorado",
                         "virginia", "north carolina", "pennsylvania", "michigan", "arizona")},
}

LOCATION_ALIASES = {
    "bengaluru": "bangalore", "blr": "bangalore", "gurugram": "gurgaon",
    "bombay": "mumbai", "new delhi": "delhi", "madras": "chennai",
    "cochin": "kochi", "mysuru": "mysore", "nyc": "new york", "sf": "san francisco",
}


def clean_text(value: str) -> str:
    """Strip HTML tags/entities and collapse whitespace."""
    value = re.sub(r"<[^>]+>", " ", html.unescape(value or ""))
    return re.sub(r"\s+", " ", value).strip()


def normalize_key(value: str) -> str:
    """Lower-case alphanumeric form used for comparisons."""
    return re.sub(r"[^a-z0-9+#]+", " ", (value or "").lower()).strip()


def normalize_company(name: str) -> str:
    """Drop legal suffixes so 'Acme Pvt Ltd' equals 'Acme'."""
    key = normalize_key(name)
    return re.sub(r"(\s+(private|pvt|limited|ltd|inc|llc|llp|corp|corporation|plc))+$", "", key)


def resolve_location(location: str) -> dict[str, str]:
    """Map free-text location to {kind, name, country, region}.

    ``kind`` is city, state, country, unknown or missing. Anything after a comma is
    treated as a qualifier ("Mysuru, India").
    """
    parts = [normalize_key(p) for p in (location or "").split(",") if normalize_key(p)]
    if not parts:
        return {"kind": "missing", "name": "", "country": "", "region": ""}
    head = LOCATION_ALIASES.get(parts[0], parts[0])
    qualifier = next((COUNTRY_NAMES[p] for p in parts[1:] if p in COUNTRY_NAMES), "")
    qualifier = qualifier or next((STATES[p] for p in parts[1:] if p in STATES), "")
    if head in COUNTRY_NAMES:
        return {"kind": "country", "name": head, "country": COUNTRY_NAMES[head], "region": ""}
    if head in CITIES:
        country, region = CITIES[head]
        return {"kind": "city", "name": head.title(), "country": qualifier or country,
                "region": region if qualifier in ("", country) else ""}
    if head in STATES:
        return {"kind": "state", "name": head.title(), "country": STATES[head], "region": ""}
    region = next((p.title() for p in parts[1:] if p in STATES), "")
    return {"kind": "unknown", "name": parts[0].title(), "country": qualifier, "region": region}


GENERIC_ROLES = {
    "engineer", "developer", "analyst", "manager", "consultant", "designer",
    "specialist", "associate", "executive", "scientist", "architect", "administrator",
    "intern", "lead", "professional", "staff", "worker", "it", "tech", "technical person",
    "someone", "employee", "candidate",
}
SENIORITY_WORDS = {"senior", "junior", "lead", "principal", "intern", "trainee", "mid",
                   "fresher", "entry", "level", "sr", "jr", "good", "great", "a", "an"}


def core_role(role: str) -> str:
    """Role without seniority/filler words."""
    return " ".join(t for t in normalize_key(role).split() if t not in SENIORITY_WORDS)


def is_generic_role(role: str) -> bool:
    core = core_role(role)
    return not core or core in GENERIC_ROLES or core.rstrip("s") in GENERIC_ROLES


TITLE_VARIANTS = {
    "data analyst": ["business intelligence analyst", "reporting analyst", "bi analyst"],
    "python developer": ["python engineer", "python software engineer",
                         "python backend developer"],
    "machine learning engineer": ["ml engineer", "ai engineer", "mlops engineer"],
    "software engineer": ["software developer", "software development engineer", "sde"],
    "data scientist": ["applied scientist", "machine learning scientist"],
    "data engineer": ["etl developer", "big data engineer", "analytics engineer"],
    "frontend developer": ["front end developer", "react developer", "ui developer"],
    "backend developer": ["back end developer", "backend engineer"],
    "full stack developer": ["full stack engineer", "fullstack developer"],
    "devops engineer": ["site reliability engineer", "platform engineer", "cloud engineer"],
    "civil engineer": ["site engineer", "structural engineer"],
    "mechanical engineer": ["mechanical design engineer"],
    "electrical engineer": ["electrical design engineer"],
    "product manager": ["product owner"],
}


def title_variants(role: str) -> list[str]:
    return TITLE_VARIANTS.get(core_role(role), [])


def _title_tokens(title: str) -> set[str]:
    text = f" {normalize_key(title)} "
    for source, target in ((" front end ", " frontend "), (" back end ", " backend "),
                           (" full stack ", " fullstack "), (" ml ", " machine learning ")):
        text = text.replace(source, target)
    return set(text.split())


def title_matches(title: str, candidates: list[str]) -> bool:
    """True when every token of at least one candidate title appears in ``title``."""
    tokens = _title_tokens(title)
    return any(_title_tokens(c) and _title_tokens(c) <= tokens for c in candidates)


def seniority_conflicts(title: str, seniority: str) -> bool:
    """True only for clear contradictions, e.g. a 'Senior' title for a junior hire."""
    tokens = _title_tokens(title)
    level = (seniority or "").lower()
    if level in ("intern", "junior", "entry"):
        return bool(tokens & {"senior", "sr", "lead", "principal", "manager", "head", "director"})
    if level in ("senior", "lead"):
        return bool(tokens & {"intern", "internship", "trainee", "junior", "jr", "fresher"})
    return False
