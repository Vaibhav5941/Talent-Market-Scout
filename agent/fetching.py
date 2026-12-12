"""Execute a search plan, letting the model choose tool calls when one is configured."""
from __future__ import annotations

import logging
from typing import Any

from langchain_core.messages import HumanMessage, ToolMessage

from config.prompts import SEARCH_PROMPT
from config.settings import Settings
from services.adzuna_service import (AdzunaAuthError, AdzunaConfigError, AdzunaError,
                                     AdzunaRateLimitError)
from services.llm_service import LLMService

logger = logging.getLogger(__name__)


class SearchSession:
    """Runs tool calls with guardrails and collects results and failures."""

    def __init__(self, search_tool: Any, plan: dict, settings: Settings) -> None:
        self.tool = search_tool
        self.plan = plan
        self.settings = settings
        self.jobs: list[dict] = []
        self.errors: list[str] = []
        self.log: list[str] = []
        self.searched: set[str] = set()
        self.total_available = 0
        self.succeeded = 0
        self.fatal = ""
        self.rate_limited = False

    def run(self, keyword: str, max_pages: int, call_id: str, chosen_by: str) -> Any:
        """Invoke the tool once. Country, location and radius always come from the plan."""
        key = keyword.strip().lower()
        if (self.fatal or self.rate_limited or key in self.searched
                or len(self.searched) >= self.settings.max_tool_calls):
            return None
        self.searched.add(key)
        args = {"keyword": keyword, "country": self.plan["country"],
                "location": self.plan["where"], "distance_km": self.plan["distance_km"],
                "max_pages": max(1, min(max_pages, self.plan["max_pages"]))}
        try:
            message = self.tool.invoke(
                {"name": self.tool.name, "args": args, "id": call_id, "type": "tool_call"})
        except (AdzunaAuthError, AdzunaConfigError) as exc:
            self.fatal = str(exc)
            return None
        except AdzunaError as exc:
            self.errors.append(f"Search '{keyword}' failed: {exc}")
            self.rate_limited = isinstance(exc, AdzunaRateLimitError)
            return None
        except ValueError as exc:  # invalid tool arguments from the model
            self.errors.append(f"Rejected tool call for '{keyword}': {type(exc).__name__}")
            return None
        result = message.artifact
        self.succeeded += 1
        self.jobs.extend(result["jobs"])
        self.errors.extend(result["warnings"])
        if key == self.plan["titles"][0].lower():
            self.total_available = result["total_available"]
        self.log.append(f"{chosen_by} searched '{keyword}' in "
                        f"{self.plan['where'] or 'whole country'} "
                        f"({self.plan['country']}): {len(result['jobs'])} postings, "
                        f"{result['pages_fetched']} page(s)")
        return message


def _model_driven(session: SearchSession, llm: LLMService) -> None:
    plan = session.plan
    messages: list = [HumanMessage(SEARCH_PROMPT.format(
        role=plan["titles"][0], titles=", ".join(plan["titles"]), country=plan["country"],
        location=plan["where"] or "whole country", max_pages=plan["max_pages"],
        max_calls=session.settings.max_tool_calls))]
    model = llm.bind_tools([session.tool])
    for _ in range(2):  # the model may look at results and search once more
        reply = model.invoke(messages)
        if not reply.tool_calls:
            return
        messages.append(reply)
        for call in reply.tool_calls:
            args = call.get("args", {})
            pages = args.get("max_pages", 1)
            message = session.run(str(args.get("keyword", "")),
                                  pages if isinstance(pages, int) else 1,
                                  call["id"], "Model")
            if message is None:
                message = ToolMessage("Skipped or failed.", tool_call_id=call["id"])
            messages.append(message)
        if session.fatal or session.rate_limited:
            return


def execute_plan(search_tool: Any, plan: dict, settings: Settings,
                 llm: LLMService) -> SearchSession:
    session = SearchSession(search_tool, plan, settings)
    if llm.available:
        try:
            _model_driven(session, llm)
        except Exception as exc:  # provider errors vary; fall back to the plan
            logger.warning("Model tool-calling failed: %s", type(exc).__name__)
            session.errors.append(
                f"LLM tool-calling failed ({type(exc).__name__}); used the planned searches.")
    # Guardrail: the requested title is always searched. Without a model, search them all.
    remaining = plan["titles"] if not session.searched else plan["titles"][:1]
    for index, title in enumerate(remaining):
        session.run(title, plan["max_pages"], f"plan-{index}", "Planner")
    if not session.succeeded and not session.fatal:
        session.fatal = ("Live job search failed, so no report was produced. "
                         + " ".join(session.errors[-2:]))
    return session
