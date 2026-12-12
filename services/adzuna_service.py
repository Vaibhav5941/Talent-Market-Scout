"""Client for the official Adzuna Jobs API (https://developer.adzuna.com/)."""
from __future__ import annotations

import logging
import time
from typing import Any, Callable

import requests

from config.settings import Settings
from models.job import JobPosting
from utils.normalization import SUPPORTED_COUNTRIES, clean_text

BASE_URL = "https://api.adzuna.com/v1/api/jobs"
logger = logging.getLogger(__name__)

SETUP_HELP = (
    "Adzuna credentials are missing. Register free at https://developer.adzuna.com/, "
    "then set ADZUNA_APP_ID and ADZUNA_APP_KEY in the .env file and restart the app."
)


class AdzunaError(Exception):
    """Base error. Messages never contain credentials or request URLs."""


class AdzunaConfigError(AdzunaError):
    pass


class AdzunaAuthError(AdzunaError):
    pass


class AdzunaRateLimitError(AdzunaError):
    pass


class AdzunaService:
    """Search postings with pagination, retries and safe error messages."""

    source_label = "adzuna_live"

    def __init__(self, settings: Settings, session: requests.Session | None = None,
                 sleep: Callable[[float], None] = time.sleep, attempts: int = 3) -> None:
        self.settings = settings
        self.session = session or requests.Session()
        self.sleep = sleep
        self.attempts = attempts

    def _get(self, country: str, page: int, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{BASE_URL}/{country}/search/{page}"
        auth = {"app_id": self.settings.adzuna_app_id, "app_key": self.settings.adzuna_app_key}
        last_error = AdzunaError("Adzuna request failed")
        for attempt in range(1, self.attempts + 1):
            delay = 2.0 ** (attempt - 1)
            try:
                response = self.session.get(url, params={**params, **auth},
                                            timeout=self.settings.request_timeout)
            except requests.Timeout:
                last_error = AdzunaError("Adzuna request timed out")
            except requests.RequestException as exc:
                # str(exc) can include the URL with keys, so report the type only.
                last_error = AdzunaError(f"Network error reaching Adzuna ({type(exc).__name__})")
            else:
                status = response.status_code
                if status in (401, 403):
                    raise AdzunaAuthError(
                        f"Adzuna rejected the credentials (HTTP {status}). "
                        "Check ADZUNA_APP_ID and ADZUNA_APP_KEY.")
                if status == 429:
                    last_error = AdzunaRateLimitError("Adzuna rate limit reached (HTTP 429)")
                    try:
                        delay = min(float(response.headers.get("Retry-After", delay)), 30.0)
                    except ValueError:
                        pass
                elif status >= 500:
                    last_error = AdzunaError(f"Adzuna server error (HTTP {status})")
                elif status >= 400:
                    raise AdzunaError(f"Adzuna rejected the request (HTTP {status})")
                else:
                    try:
                        payload = response.json()
                    except ValueError:
                        raise AdzunaError("Adzuna returned a non-JSON response") from None
                    if not isinstance(payload, dict):
                        raise AdzunaError("Adzuna returned an unexpected response shape")
                    return payload
            if attempt < self.attempts:
                logger.warning("%s; retry %s", last_error, attempt)
                self.sleep(delay)
        raise last_error

    @staticmethod
    def parse(raw: dict[str, Any], keyword: str, source: str = "adzuna") -> JobPosting | None:
        """Convert one API record; records without an id or title are skipped."""
        if not raw.get("id") or not raw.get("title"):
            return None
        location = raw.get("location") or {}

        def number(value: Any) -> float | None:
            try:
                result = float(value)
            except (TypeError, ValueError):
                return None
            return result if result > 0 else None

        return JobPosting(
            id=str(raw["id"]),
            title=clean_text(raw["title"]),
            company=clean_text((raw.get("company") or {}).get("display_name", "")),
            location=clean_text(location.get("display_name", "")),
            location_area=location.get("area") or [],
            description=clean_text(raw.get("description", "")),
            url=raw.get("redirect_url", ""),
            created=raw.get("created", ""),
            salary_min=number(raw.get("salary_min")),
            salary_max=number(raw.get("salary_max")),
            salary_is_predicted=str(raw.get("salary_is_predicted", "0")) == "1",
            contract_type=raw.get("contract_type", "") or "",
            contract_time=raw.get("contract_time", "") or "",
            source=source,
            search_keyword=keyword,
        )

    def search(self, keyword: str, country: str, where: str = "", max_pages: int = 1,
               distance_km: int | None = None) -> dict[str, Any]:
        """Return ``{jobs, total_available, pages_fetched, warnings}``.

        A failure after at least one good page yields partial results with a warning;
        a failure on the first page raises, so it is never mistaken for "no jobs".
        """
        if not self.settings.has_adzuna:
            raise AdzunaConfigError(SETUP_HELP)
        country = country.lower()
        if country not in SUPPORTED_COUNTRIES:
            raise AdzunaError(f"Adzuna does not cover country code '{country}'")
        if not keyword.strip():
            raise AdzunaError("A search keyword is required")

        per_page = self.settings.results_per_page
        params: dict[str, Any] = {"what": keyword.strip(), "results_per_page": per_page,
                                  "content-type": "application/json"}
        if where:
            params["where"] = where
            if distance_km:
                params["distance"] = distance_km
        jobs: list[dict] = []
        warnings: list[str] = []
        total, fetched = 0, 0
        for page in range(1, max(1, max_pages) + 1):
            try:
                payload = self._get(country, page, params)
            except AdzunaAuthError:
                raise
            except AdzunaError as exc:
                if fetched == 0:
                    raise
                warnings.append(f"Stopped after page {page - 1} for '{keyword}': {exc}")
                break
            fetched += 1
            total = int(payload.get("count") or total)
            results = payload.get("results") or []
            jobs.extend(job.model_dump() for raw in results
                        if (job := self.parse(raw, keyword)) is not None)
            if len(results) < per_page:
                break
        return {"jobs": jobs, "total_available": total, "pages_fetched": fetched,
                "warnings": warnings}
