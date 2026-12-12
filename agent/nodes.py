"""Graph nodes for understanding the request and collecting postings."""
from __future__ import annotations

from langgraph.types import interrupt

from agent.clarification import apply_answers, build_questions, normalise_resume_value
from agent.fetching import execute_plan
from agent.intake import extract_request
from agent.state import ScoutState
from agent.tools import make_search_tool
from config.settings import Settings
from models.request import SearchPlan
from services.job_processor import process_postings
from services.llm_service import LLMService
from utils.normalization import is_generic_role, resolve_location, title_variants


class SearchNodes:
    """Nodes 1-8. Dependencies are injected so tests can replace them."""

    def __init__(self, settings: Settings, client: object, llm: LLMService) -> None:
        self.settings = settings
        self.llm = llm
        self.search_tool = make_search_tool(client)

    # 1
    def intake_request(self, state: ScoutState) -> dict:
        form = state["form"]
        request, notes = extract_request(form, self.llm)
        initial = form.get("text") or ", ".join(
            f"{k}: {v}" for k, v in form.items() if v)
        if form.get("text") and form.get("additional_info"):
            initial += f" (additional info: {form['additional_info']})"
        if not self.llm.available:
            notes.append("No LLM configured: rule-based parsing and templated summary used.")
        return {**request.model_dump(), "initial_request": initial, "country": "",
                "clarification_questions": [], "clarification_answers": [],
                "clarification_rounds": 0, "retry_count": 0, "job_postings": [],
                "total_available": 0, "report_attempts": 0, "fatal_error": "",
                "minimum_required_postings": self.settings.min_postings,
                "run_notes": notes}

    # 2
    def validate_request(self, state: ScoutState) -> dict:
        role, location = state.get("role", ""), state.get("location", "")
        country = state.get("country") or resolve_location(location)["country"]
        questions = build_questions(role, location, country)
        if not questions:
            return {"pending_questions": [], "country": country}
        if state.get("clarification_rounds", 0) < self.settings.max_clarification_rounds:
            return {"pending_questions": questions, "country": country}
        # Out of rounds: continue only if a search is still meaningful.
        place = resolve_location(location)
        if role and place["name"] and country:
            note = (f"'{role}' stayed ambiguous after {state['clarification_rounds']} rounds; "
                    "searched it as written, so results mix several specialisations.")
            return {"pending_questions": [], "country": country,
                    "assumptions": [note] if is_generic_role(role) else []}
        return {"pending_questions": [], "fatal_error":
                "A job title, a location and its country are required. Please submit a "
                "more specific request."}

    # 3
    def clarify_request(self, state: ScoutState) -> dict:
        # LangGraph re-runs this node on resume, so nothing with side effects
        # may happen before interrupt().
        pending = state["pending_questions"]
        value = interrupt({"questions": pending,
                           "round": state.get("clarification_rounds", 0) + 1})
        answers = normalise_resume_value(value, pending)
        role, location, country = apply_answers(
            state.get("role", ""), state.get("location", ""), state.get("country", ""), answers)
        return {"role": role, "location": location, "country": country,
                "pending_questions": [],
                "clarification_rounds": state.get("clarification_rounds", 0) + 1,
                "clarification_questions": state["clarification_questions"]
                + [q["question"] for q in pending],
                "clarification_answers": state["clarification_answers"]
                + [answers.get(q["field"], "") or "(no answer)" for q in pending]}

    # 4
    def plan_search(self, state: ScoutState) -> dict:
        place = resolve_location(state["location"])
        role = state["role"].strip()
        where = "" if place["kind"] == "country" else place["name"]
        assumptions = [f"Country code '{state['country']}' inferred for '{state['location']}'."]
        if place["kind"] in ("state", "country"):
            assumptions.append(f"Searching all of {place['name']}; no single city was given.")
        plan = SearchPlan(
            titles=[role, *title_variants(role)[:2]], country=state["country"], where=where,
            requested_location="" if place["kind"] == "country" else place["name"],
            max_pages=self.settings.max_pages, assumptions=assumptions)
        return {"search_plan": plan.model_dump(), "assumptions": assumptions}

    # 5
    def fetch_jobs(self, state: ScoutState) -> dict:
        session = execute_plan(self.search_tool, state["search_plan"], self.settings, self.llm)
        update: dict = {"job_postings": state.get("job_postings", []) + session.jobs,
                        "errors": session.errors, "run_notes": session.log}
        if session.total_available:
            update["total_available"] = session.total_available
        # A failed retry keeps the postings already collected.
        if session.fatal and not state.get("job_postings"):
            update["fatal_error"] = session.fatal
        elif session.fatal:
            update["errors"] = session.errors + [session.fatal]
        return update

    # 6
    def deduplicate_jobs(self, state: ScoutState) -> dict:
        plan = state["search_plan"]
        seniority = state.get("seniority", "") if plan["broadening_level"] == 0 else ""
        unique, stats = process_postings(
            state["job_postings"], state["role"], plan["titles"], seniority)
        return {"unique_postings": unique, "processing_stats": stats}

    # 7
    def evaluate_posting_count(self, state: ScoutState) -> dict:
        count, needed = len(state["unique_postings"]), state["minimum_required_postings"]
        return {"run_notes": [f"Attempt {state['retry_count'] + 1}: {count} unique relevant "
                              f"postings (target {needed})."]}

    # 8
    def broaden_search(self, state: ScoutState) -> dict:
        plan = SearchPlan(**state["search_plan"])
        level = state["retry_count"] + 1
        plan.broadening_level = level
        plan.max_pages = min(plan.max_pages + 1, 5)
        if level == 1:
            plan.titles = [state["role"], *title_variants(state["role"])]
            plan.distance_km = 50 if plan.where else None
            note = "Retry 1: added title variants, more pages, 50 km radius, no seniority filter."
        else:
            place = resolve_location(state["location"])
            region = place["region"]
            plan.distance_km = None
            if region and region.lower() != plan.where.lower():
                plan.where = region
                note = f"Retry 2: widened location to {region}."
            else:
                plan.where = ""
                note = "Retry 2: widened location to the whole country."
        plan.assumptions.append(note)
        return {"search_plan": plan.model_dump(), "retry_count": level,
                "assumptions": [note]}
