"""Turn the form and free text into a structured hiring request."""
from __future__ import annotations

import re

from config.prompts import INTAKE_PROMPT
from models.request import HiringRequest
from services.llm_service import LLMError, LLMService

SENIORITY_PATTERN = r"\b(intern|junior|jr|mid[- ]level|senior|sr|lead|principal|fresher)\b"
SENIORITY_MAP = {"jr": "Junior", "sr": "Senior", "fresher": "Junior", "principal": "Lead",
                 "mid-level": "Mid", "mid level": "Mid"}


def parse_with_rules(text: str) -> HiringRequest:
    """Handle 'Role, Location' and 'hire a Role in Location'."""
    text = re.sub(r"^\s*(we\s+)?(need|want|looking|hiring|hire)(\s+(to|for))?(\s+hire)?"
                  r"\s+(an?\s+)?", "", text.strip().rstrip("."), flags=re.IGNORECASE)
    match = re.match(r"^(.*?)\s+(?:in|at|based in)\s+(.+)$", text, flags=re.IGNORECASE)
    if match:
        role, location = match.group(1), match.group(2)
    else:
        role, _, location = text.partition(",")
    level = re.search(SENIORITY_PATTERN, role, flags=re.IGNORECASE)
    seniority = ""
    if level:
        word = level.group(1).lower()
        seniority = SENIORITY_MAP.get(word, word.title())
        role = re.sub(SENIORITY_PATTERN, "", role, flags=re.IGNORECASE)
    return HiringRequest(role=role.strip(" ,"), location=location.strip(" ,"),
                         seniority=seniority)


def extract_request(form: dict[str, str], llm: LLMService) -> tuple[HiringRequest, list[str]]:
    """Explicit form fields always win over anything parsed from text."""
    form = {k: (v or "").strip() for k, v in form.items()}
    request = HiringRequest(**{k: form.get(k, "") for k in HiringRequest.model_fields})
    free_text = form.get("text") or form.get("additional_info", "")
    notes: list[str] = []
    if free_text and not all((request.role, request.location, request.seniority,
                              request.work_mode)):
        try:
            parsed = llm.structured(HiringRequest, INTAKE_PROMPT.format(request=free_text))
        except LLMError:
            # Rules only understand the "Role, Location" style main request.
            parsed = parse_with_rules(form["text"]) if form.get("text") else HiringRequest()
            if llm.available:
                notes.append("LLM parsing failed; rule-based parsing was used.")
        for field in HiringRequest.model_fields:
            if not getattr(request, field):
                setattr(request, field, getattr(parsed, field))
    elif request.role and not request.seniority:
        parsed = parse_with_rules(f"{request.role}, x")
        if parsed.seniority:
            request.seniority, request.role = parsed.seniority, parsed.role
    return request, notes
