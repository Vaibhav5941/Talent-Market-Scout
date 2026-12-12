"""Rules that decide what to ask and how to apply the answers."""
from __future__ import annotations

from utils.normalization import (COUNTRY_NAMES, SUPPORTED_COUNTRIES, core_role,
                                 is_generic_role, normalize_key, resolve_location)

VAGUE_ANSWERS = {"", "any", "anything", "not sure", "dont know", "don t know", "idk",
                 "whatever", "none", "na", "n a", "no idea", "unsure", "maybe"}
KEEP_BROAD = {"anywhere", "no", "any", "all", "whole state", "statewide", "entire state",
              "nationwide", "whole country", "keep statewide", "none", ""}
ROLE_NOUNS = {"engineer", "developer", "analyst", "manager", "consultant", "designer",
              "specialist", "scientist", "architect", "administrator", "accountant",
              "nurse", "teacher", "technician", "recruiter"}


def build_questions(role: str, location: str, country: str) -> list[dict[str, str]]:
    """Return 0-3 questions as ``{field, question}``."""
    questions: list[dict[str, str]] = []
    place = resolve_location(location)
    core = core_role(role)
    if is_generic_role(role):
        if core == "engineer":
            text = ("Which engineering discipline do you mean: software, civil, mechanical, "
                    "electrical or another?")
        elif core:
            text = f"What kind of {core}? Please give the specialisation or full job title."
        else:
            text = "What job title are you hiring for?"
        questions.append({"field": "role", "question": text})
    if place["kind"] == "missing":
        questions.append({"field": "location", "question":
                          "Where is the role based? Give a city and country."})
    elif not (place["country"] or country):
        questions.append({"field": "country", "question":
                          f"Which country is {place['name']} in?"})
    elif questions and place["kind"] in ("state", "country"):
        questions.append({"field": "location", "question":
                          f"Is there a specific city in {place['name']}, or should I search "
                          "the whole area?"})
    return questions[:3]


def apply_answers(role: str, location: str, country: str,
                  answers: dict[str, str]) -> tuple[str, str, str]:
    """Merge answers into the request; vague answers change nothing."""
    answer = str(answers.get("role", "")).strip()
    if normalize_key(answer) not in VAGUE_ANSWERS:
        words = normalize_key(answer).split()
        generic = core_role(role)
        if set(words) & ROLE_NOUNS or not generic:
            role = answer
        else:  # "software" + "engineer"
            role = f"{answer} {generic}"
        role = role.title()

    answer = str(answers.get("location", "")).strip()
    words = set(normalize_key(answer).split())
    keep = normalize_key(answer) in KEEP_BROAD | VAGUE_ANSWERS or words & {
        "whole", "entire", "anywhere", "statewide", "nationwide"}
    if answer and not keep:
        before, after = resolve_location(location), resolve_location(answer)
        if before["kind"] in ("state", "country") and after["kind"] == "unknown":
            country = before["country"]
        location = answer

    answer = normalize_key(str(answers.get("country", "")))
    if answer in COUNTRY_NAMES:
        country = COUNTRY_NAMES[answer]
    elif answer in SUPPORTED_COUNTRIES:
        country = answer
    return role, location, country


def normalise_resume_value(value: object, pending: list[dict[str, str]]) -> dict[str, str]:
    """Accept a dict keyed by field, a list in question order, or one string."""
    if isinstance(value, dict):
        return {str(k): str(v) for k, v in value.items()}
    values = value if isinstance(value, list) else [value]
    return {q["field"]: str(v or "") for q, v in zip(pending, values)}
