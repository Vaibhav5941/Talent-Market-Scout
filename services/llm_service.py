"""Provider-neutral LLM access. Every call has a safe failure mode."""
from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel, Field

from config import prompts
from config.settings import Settings

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Raised when the model is unavailable or returns unusable output."""


class SkillVocabulary(BaseModel):
    technical: list[str] = Field(default_factory=list)
    soft: list[str] = Field(default_factory=list)


class Summary(BaseModel):
    summary: str


def create_chat_model(settings: Settings) -> Any:
    """Build a LangChain chat model, or return None when no LLM is configured."""
    if not settings.has_llm:
        return None
    options = {"model": settings.llm_model, "api_key": settings.llm_api_key,
               "timeout": 60, "max_retries": 2}
    if settings.llm_provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(**options)
    if settings.llm_provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(**options)
    from langchain_anthropic import ChatAnthropic
    return ChatAnthropic(**options)


class LLMService:
    """Thin wrapper so the rest of the code never depends on a specific provider."""

    def __init__(self, model: Any = None) -> None:
        self.model = model

    @property
    def available(self) -> bool:
        return self.model is not None

    def structured(self, schema: type[BaseModel], prompt: str, attempts: int = 2) -> BaseModel:
        """Return a validated ``schema`` instance, retrying invalid output once."""
        if not self.available:
            raise LLMError("no LLM configured")
        last: Exception | None = None
        for _ in range(attempts):
            try:
                result = self.model.with_structured_output(schema).invoke(prompt)
                if isinstance(result, dict):
                    result = schema.model_validate(result)
                if isinstance(result, schema):
                    return result
                last = LLMError("model returned no structured output")
            except Exception as exc:  # provider SDKs raise many unrelated types
                last = exc
        # Only the type is logged: provider messages may echo request details.
        logger.warning("LLM structured call failed: %s", type(last).__name__)
        raise LLMError(f"LLM call failed ({type(last).__name__})")

    def bind_tools(self, tools: list) -> Any:
        if not self.available:
            raise LLMError("no LLM configured")
        return self.model.bind_tools(tools)

    def suggest_skills(self, role: str, known: list[str], excerpts: list[str]) -> SkillVocabulary:
        return self.structured(SkillVocabulary, prompts.VOCABULARY_PROMPT.format(
            role=role, known=", ".join(known), excerpts="\n---\n".join(excerpts)))
