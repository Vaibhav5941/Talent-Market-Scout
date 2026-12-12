"""Graph nodes for analysis, report generation, validation and export."""
from __future__ import annotations

import json
import uuid

from pydantic import ValidationError

from agent.state import ScoutState
from config.prompts import SUMMARY_PROMPT
from config.settings import Settings
from models.report import MarketBrief, RunNotes, split_sentences
from services import market_analyzer as ma
from services.job_processor import analyse_demand
from services.llm_service import LLMError, LLMService, Summary
from services.salary_analyzer import analyse_salaries
from utils.export import export_brief
from utils.normalization import SUPPORTED_COUNTRIES, normalize_key

EXCERPTS_PER_BATCH = 40


class ReportNodes:
    """Nodes 9-14."""

    def __init__(self, settings: Settings, client: object, llm: LLMService) -> None:
        self.settings = settings
        self.llm = llm
        self.data_source = getattr(client, "source_label", "adzuna_live")

    # 9
    def analyse_demand(self, state: ScoutState) -> dict:
        demand = analyse_demand(state["unique_postings"],
                                state["search_plan"]["requested_location"])
        return {"analysis_results": {"demand": demand}}

    # 10
    def analyse_compensation(self, state: ScoutState) -> dict:
        country = state["country"]
        salary = analyse_salaries(state["unique_postings"], country,
                                  SUPPORTED_COUNTRIES[country])
        return {"analysis_results": {"salary": salary}}

    # 11
    def analyse_skills(self, state: ScoutState) -> dict:
        postings = state["unique_postings"]
        settings = self.settings
        technical: list[str] = []
        soft: list[str] = []
        errors: list[str] = []
        if self.llm.available:
            known = [*ma.TECHNICAL_SKILLS, *ma.SOFT_SKILLS]
            for batch in ma.make_batches(postings, settings.batch_threshold, settings.batch_size):
                excerpts = [f"{p['title']}: {p.get('description', '')[:500]}"
                            for p in batch[:EXCERPTS_PER_BATCH]]
                try:
                    vocabulary = self.llm.suggest_skills(state["role"], known, excerpts)
                except LLMError as exc:
                    errors.append(f"Skill discovery skipped for a batch: {exc}")
                    continue
                technical += vocabulary.technical
                soft += vocabulary.soft
        skills = ma.analyse_skills(postings, technical, soft,
                                   settings.batch_threshold, settings.batch_size)
        return {"analysis_results": {"skills": skills}, "errors": errors}

    def _limitations(self, state: ScoutState, broadened: bool) -> list[str]:
        results, stats = state["analysis_results"], state["processing_stats"]
        demand, salary = results["demand"], results["salary"]
        plan, count = state["search_plan"], len(state["unique_postings"])
        items = [
            "Covers Adzuna listings only, capped by the page limit; not the whole job market.",
            "Adzuna returns truncated descriptions, so skill frequencies are likely undercounts.",
            "The hiring outlook uses demand-side signals only; candidate supply is not measured.",
        ]
        if count < state["minimum_required_postings"]:
            items.append(f"Only {count} relevant postings (target "
                         f"{state['minimum_required_postings']}) after "
                         f"{state['retry_count']} retries.")
        if broadened:
            items.append(f"The location was widened: {demand['in_requested_location']} of "
                         f"{count} postings are in {plan['requested_location']}.")
        if salary["predicted_excluded"]:
            items.append(f"{salary['predicted_excluded']} Adzuna-predicted salaries were "
                         "excluded from salary statistics.")
        if salary["unknown_period_excluded"]:
            items.append(f"{salary['unknown_period_excluded']} salaries with an unclear pay "
                         "period were excluded.")
        wanted = state.get("currency", "").upper()
        if wanted and wanted not in ("LOCAL", salary["currency"]):
            items.append(f"{wanted} was requested, but figures stay in {salary['currency']}; "
                         "no exchange-rate conversion is applied.")
        if state.get("work_mode", "").lower() in ("remote", "hybrid"):
            items.append(f"Adzuna has no work-mode filter; {demand['remote_mentions']} of "
                         f"{count} postings mention 'remote'.")
        if state.get("total_available"):
            items.append(f"Adzuna reported {state['total_available']:,} raw matches for the "
                         "latest primary query before filtering.")
        items.append(f"Removed {stats['duplicates_removed']} duplicates and "
                     f"{stats['irrelevant_removed']} irrelevant postings.")
        return items + state.get("errors", [])

    def _summary(self, state: ScoutState, outlook: str, use_llm: bool) -> str:
        results = state["analysis_results"]
        demand, salary, skills = results["demand"], results["salary"], results["skills"]
        fallback = ma.template_summary(state["role"], state["location"], demand, salary,
                                       skills, outlook)
        if not (use_llm and self.llm.available and demand["total_postings"]):
            return fallback
        facts = json.dumps({
            "role": state["role"], "location": state["location"], "outlook": outlook,
            "unique_postings": demand["total_postings"],
            "currency": salary["currency"],
            "annual_median_salary": round(salary["periods"]["annual"]["median"])
            if "annual" in salary["periods"] else "insufficient data",
            "salary_disclosure_percent": salary["disclosure_rate"],
            "top_technical_skills": [n for n, _ in skills["technical"][:3]],
        })
        try:
            text = self.llm.structured(Summary, SUMMARY_PROMPT.format(facts=facts)).summary
        except LLMError:
            return fallback
        valid = 2 <= len(split_sentences(text)) <= 3 and ma.numbers_supported(text, facts)
        return text if valid else fallback

    # 12
    def generate_market_brief(self, state: ScoutState) -> dict:
        results = state["analysis_results"]
        demand, salary, skills = results["demand"], results["salary"], results["skills"]
        plan = state["search_plan"]
        broadened = plan["broadening_level"] >= 2
        outlook, explanation = ma.hiring_outlook(demand)
        attempts = state.get("report_attempts", 0)
        notes = RunNotes(
            initial_request=state["initial_request"],
            clarification_questions=state["clarification_questions"],
            clarification_answers=state["clarification_answers"],
            search_assumptions=state.get("assumptions", []),
            postings_retrieved=state["processing_stats"]["retrieved"],
            unique_postings_analysed=len(state["unique_postings"]),
            retries=state["retry_count"],
            data_limitations=self._limitations(state, broadened),
            search_log=state.get("run_notes", []))
        brief = {
            "title": f"Talent market brief: {state['role'].title()}, {state['location']}",
            "generated_at": ma.now_iso(),
            "data_source": self.data_source,
            "summary": self._summary(state, outlook, use_llm=attempts == 0),
            "demand": ma.demand_insights(demand, broadened),
            "compensation": ma.compensation_insights(salary, broadened),
            "skills": ma.skill_insights(skills, broadened),
            "recommendations": ma.recommend(state["role"], state.get("seniority", ""),
                                            demand, salary, skills, broadened),
            "hiring_outlook": outlook,
            "outlook_explanation": explanation,
            "run_notes": notes,
            "metrics": {"demand": demand, "salary": salary, "skills": skills},
            "references": [{"id": p["id"], "title": p["title"], "company": p["company"],
                            "location": p["location"], "url": p["url"]}
                           for p in state["unique_postings"]],
        }
        return {"market_brief": brief, "report_attempts": attempts + 1}

    # 13
    def validate_report(self, state: ScoutState) -> dict:
        try:
            brief = MarketBrief.model_validate(state["market_brief"])
        except ValidationError as exc:
            problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()]
        else:
            problems = ma.check_report(brief)
            if not problems:
                return {"market_brief": brief.model_dump(mode="json"), "report_problems": []}
        update: dict = {"report_problems": problems}
        if state.get("report_attempts", 0) >= 2:
            update["fatal_error"] = "Report validation failed: " + "; ".join(problems[:3])
            update["market_brief"] = {}
        return update

    # 14
    def export_report(self, state: ScoutState) -> dict:
        brief = MarketBrief.model_validate(state["market_brief"])
        slug = "-".join(normalize_key(f"{state['role']} {state['location']}").split())[:60]
        folder = self.settings.output_dir / f"{slug}-{uuid.uuid4().hex[:6]}"
        try:
            return {"export_paths": export_brief(brief, folder)}
        except OSError as exc:  # the UI can still offer downloads from memory
            return {"export_paths": {}, "errors": [f"Could not write files: {exc.strerror}"]}
