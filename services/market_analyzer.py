"""Skill extraction, confidence scoring, hiring outlook and report assembly."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from models.report import Confidence, Insight, MarketBrief, Recommendations

# canonical name -> aliases (matched case-insensitively on word boundaries)
TECHNICAL_SKILLS: dict[str, list[str]] = {
    "Python": ["python"],
    "SQL": ["sql"],
    "Excel": ["excel", "ms excel", "microsoft excel"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo db"],
    "Java": ["java"],
    "JavaScript": ["javascript"],
    "TypeScript": ["typescript"],
    "C++": ["c++"],
    "C#": ["c#"],
    "Go": ["golang"],
    "R": ["r programming", "rstudio", "r language"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "GCP": ["gcp", "google cloud"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Git": ["git"],
    "Linux": ["linux"],
    "Django": ["django"],
    "Flask": ["flask"],
    "FastAPI": ["fastapi", "fast api"],
    "React": ["react", "reactjs", "react.js"],
    "Node.js": ["node.js", "nodejs"],
    "REST APIs": ["rest api", "rest apis", "restful"],
    "Machine Learning": ["machine learning"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "LLMs": ["llm", "llms", "large language models"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "Pandas": ["pandas"],
    "Spark": ["spark", "pyspark"],
    "Hadoop": ["hadoop"],
    "Airflow": ["airflow"],
    "Kafka": ["kafka"],
    "Snowflake": ["snowflake"],
    "Databricks": ["databricks"],
    "ETL": ["etl"],
    "Statistics": ["statistics", "statistical analysis"],
    "Data Visualization": ["data visualization", "data visualisation"],
    "Data Modelling": ["data modelling", "data modeling"],
    "CI/CD": ["ci/cd", "cicd"],
    "AutoCAD": ["autocad"],
    "SolidWorks": ["solidworks"],
    "STAAD Pro": ["staad pro", "staad.pro"],
    "MATLAB": ["matlab"],
    "PLC": ["plc"],
    "SAP": ["sap"],
    "Salesforce": ["salesforce"],
}
SOFT_SKILLS: dict[str, list[str]] = {
    "Communication": ["communication", "communicate"],
    "Problem Solving": ["problem solving", "problem-solving"],
    "Teamwork": ["teamwork", "team player", "collaboration", "collaborative"],
    "Leadership": ["leadership"],
    "Analytical Thinking": ["analytical"],
    "Attention to Detail": ["attention to detail", "detail oriented", "detail-oriented"],
    "Stakeholder Management": ["stakeholder management", "stakeholders"],
    "Time Management": ["time management"],
    "Adaptability": ["adaptability", "adaptable"],
}


def _pattern(aliases: list[str]) -> re.Pattern:
    body = "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))
    return re.compile(rf"(?<![A-Za-z0-9+#])(?:{body})(?![A-Za-z0-9+#])", re.IGNORECASE)


def _count_batch(batch: list[dict], vocabulary: dict[str, re.Pattern]) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for job in batch:
        text = f"{job.get('title', '')} . {job.get('description', '')}"
        for skill, pattern in vocabulary.items():
            if pattern.search(text):  # search, not findall: once per posting
                found.setdefault(skill, set()).add(job["id"])
    return found


def make_batches(postings: list[dict], threshold: int = 200, size: int = 100) -> list[list[dict]]:
    """One batch up to ``threshold`` postings, otherwise chunks of ``size``."""
    if len(postings) <= threshold:
        return [postings] if postings else []
    return [postings[i : i + size] for i in range(0, len(postings), size)]


def analyse_skills(
    postings: list[dict],
    extra_technical: list[str] | None = None,
    extra_soft: list[str] | None = None,
    threshold: int = 200,
    size: int = 100,
) -> dict:
    """Count skills per posting; batches are merged by union of posting ids.

    ``extra_*`` are LLM-suggested names. They only count when the literal term is
    found in posting text, so a hallucinated skill ends up with zero and is dropped.
    """
    groups = {"technical": dict(TECHNICAL_SKILLS), "soft": dict(SOFT_SKILLS)}
    known = {a for group in groups.values() for names in group.values() for a in names}
    for kind, extras in (("technical", extra_technical), ("soft", extra_soft)):
        for name in (extras or [])[:25]:
            name = name.strip()
            if 2 <= len(name) <= 40 and name.lower() not in known:
                groups[kind][name] = [name.lower()]
                known.add(name.lower())
    batches = make_batches(postings, threshold, size)
    result: dict = {
        "postings_analysed": len({p["id"] for p in postings}),
        "batches": len(batches),
    }
    for kind, skills in groups.items():
        vocabulary = {name: _pattern(aliases) for name, aliases in skills.items()}
        merged: dict[str, set[str]] = {}
        for batch in batches:
            for skill, ids in _count_batch(batch, vocabulary).items():
                merged.setdefault(skill, set()).update(ids)
        ranked = sorted(merged.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        result[kind] = [[name, len(ids)] for name, ids in ranked[:15]]
    return result


# ---------------------------------------------------------------- confidence
LEVELS: list[Confidence] = ["Low", "Medium", "High"]


def confidence(
    evidence: int, *, consistent: bool = True, broadened: bool = False, cap: Confidence = "High"
) -> Confidence:
    """High >= 30 postings, Medium >= 10, else Low; one step down for each of
    inconsistent evidence and a geographically broadened search; then capped."""
    level = 2 if evidence >= 30 else 1 if evidence >= 10 else 0
    level -= int(not consistent) + int(broadened)
    return LEVELS[max(0, min(level, LEVELS.index(cap)))]


def hiring_outlook(demand: dict) -> tuple[str, str]:
    """Rule-based demand-side proxy. Candidate supply is not observable from postings."""
    total, dated = demand["total_postings"], demand["dated_postings"]
    old = demand["recency"]["31+ days"]
    employers = demand["distinct_employers"]
    if total == 0:
        return (
            "Hard to fill",
            "No relevant postings were found, so this is a low-evidence "
            "default for a thin or unmeasurable market.",
        )
    if total < 10:
        return (
            "Hard to fill",
            f"Only {total} relevant postings were found, which points to "
            "a thin or niche local market.",
        )
    if dated >= 10 and old / dated >= 0.4:
        return (
            "Hard to fill",
            f"{old} of {dated} dated postings have been open for over "
            "30 days, suggesting roles stay unfilled.",
        )
    if total >= 50 or employers >= 25:
        return (
            "Competitive",
            f"{total} relevant postings from {employers} named employers "
            "indicate many companies hiring for the same talent.",
        )
    return (
        "Favourable",
        f"Moderate demand ({total} postings, {employers} named employers) "
        "without a large share of long-open roles.",
    )


# ---------------------------------------------------------------- insights
def money(value: float, currency: str) -> str:
    return f"{currency} {value:,.0f}"


def _pct(part: int, whole: int) -> int:
    return round(100 * part / whole) if whole else 0


def demand_insights(demand: dict, broadened: bool) -> list[Insight]:
    total = demand["total_postings"]
    if not total:
        return [
            Insight(
                finding="No relevant postings were found.",
                confidence="Low",
                evidence_count=0,
                justification="All searches returned no usable match.",
            )
        ]
    items = [
        Insight(
            finding=f"{total} unique relevant postings were analysed.",
            confidence=confidence(total, broadened=broadened),
            evidence_count=total,
            justification="Count after duplicate and relevance filtering; "
            "a sample, not the whole market.",
        )
    ]
    dated = demand["dated_postings"]
    if dated:
        recent = demand["recency"]["0-7 days"] + demand["recency"]["8-30 days"]
        items.append(
            Insight(
                finding=f"{_pct(recent, dated)}% of dated postings were published "
                f"in the last 30 days.",
                confidence=confidence(dated, broadened=broadened),
                evidence_count=dated,
                justification=f"{recent} of {dated} postings with a posting date.",
            )
        )
    if demand["top_employers"]:
        names = ", ".join(f"{n} ({c})" for n, c in demand["top_employers"][:3])
        named = demand["postings_with_employer"]
        repeat = demand["top_employers"][0][1] > 1
        items.append(
            Insight(
                finding=f"Most frequent employers: {names}.",
                confidence=confidence(named, consistent=repeat, broadened=broadened),
                evidence_count=named,
                justification="Counted over postings that name an employer"
                + ("." if repeat else "; no employer appears twice."),
            )
        )
    if demand["top_locations"]:
        name, count = demand["top_locations"][0]
        items.append(
            Insight(
                finding=f"Largest share of postings is in {name} ({_pct(count, total)}%).",
                confidence=confidence(
                    total, consistent=count / total >= 0.25, broadened=broadened
                ),
                evidence_count=total,
                justification=f"{count} of {total} postings list this location.",
            )
        )
    return items


def compensation_insights(salary: dict, broadened: bool) -> list[Insight]:
    total, disclosed = salary["total_postings"], salary["disclosed_count"]
    currency = salary["currency"]
    items = [
        Insight(
            finding=f"{salary['disclosure_rate']}% of postings state a salary "
            f"({disclosed} of {total}).",
            confidence=confidence(total, broadened=broadened),
            evidence_count=total,
            justification="Adzuna-predicted salaries are not counted as disclosed.",
        )
    ]
    cap: Confidence = "Medium" if salary["disclosure_rate"] < 20 else "High"
    for period, stats in salary["periods"].items():
        spread_ok = (
            stats["p25"] is not None and (stats["p75"] - stats["p25"]) <= 0.6 * stats["median"]
        )
        level = confidence(stats["count"], consistent=spread_ok, broadened=broadened, cap=cap)
        text = (
            f"Median {period} salary is {money(stats['median'], currency)} "
            f"(range {money(stats['min'], currency)} to {money(stats['max'], currency)}"
        )
        if stats["p25"] is not None:
            text += (
                f"; middle 50%: {money(stats['p25'], currency)} to "
                f"{money(stats['p75'], currency)}"
            )
        items.append(
            Insight(
                finding=text + ").",
                confidence=level,
                evidence_count=stats["count"],
                justification="Midpoints of employer-stated ranges; "
                + ("spread is moderate." if spread_ok else "spread is wide or sample tiny."),
            )
        )
    if not salary["periods"]:
        items.append(
            Insight(
                finding="There is not enough salary data to estimate pay.",
                confidence="Low",
                evidence_count=0,
                justification="No usable employer-stated salary was found.",
            )
        )
    return items


def skill_insights(skills: dict, broadened: bool) -> list[Insight]:
    analysed = skills["postings_analysed"]
    items = []
    for kind, limit in (("technical", 5), ("soft", 3)):
        for name, count in skills[kind][:limit]:
            share = count / analysed
            items.append(
                Insight(
                    finding=f"{name} ({kind}) appears in {count} of {analysed} postings "
                    f"({_pct(count, analysed)}%).",
                    confidence=confidence(
                        analysed,
                        consistent=share >= 0.1 and count >= 3,
                        broadened=broadened,
                        cap="Medium",
                    ),
                    evidence_count=count,
                    justification="Matched once per posting; capped at Medium because Adzuna "
                    "descriptions are truncated.",
                )
            )
    return items or [
        Insight(
            finding="No listed skills were detected.",
            confidence="Low",
            evidence_count=0,
            justification="No skill terms matched.",
        )
    ]


def recommend(
    role: str, seniority: str, demand: dict, salary: dict, skills: dict, broadened: bool
) -> Recommendations:
    title = role.title()
    if seniority and seniority.lower() not in title.lower() and seniority.lower() != "mid":
        title = f"{seniority.title()} {title}"
    stats = salary["periods"].get("annual")
    if stats and stats["count"] >= 5:
        band = (
            f"{money(stats['p25'], salary['currency'])} to "
            f"{money(stats['p75'], salary['currency'])} per year"
        )
        level = confidence(
            stats["count"],
            broadened=broadened,
            cap="Medium" if salary["disclosure_rate"] < 20 else "High",
        )
        used, why = stats["count"], "25th-75th percentile of employer-stated annual salaries."
    else:
        band = "Not enough disclosed salary data to suggest a band"
        level, used = "Low", stats["count"] if stats else 0
        why = "Fewer than 5 usable annual salaries."
    return Recommendations(
        suggested_job_title=title,
        suggested_salary_band=band,
        top_skills=[name for name, _ in skills["technical"][:5]],
        confidence=level,
        evidence_count=used,
        justification=why,
    )


def template_summary(
    role: str, location: str, demand: dict, salary: dict, skills: dict, outlook: str
) -> str:
    """Deterministic summary used when the LLM is absent or fails validation."""
    first = (
        f"The search found {demand['total_postings']} unique relevant postings for "
        f"{role.title()} in {location or 'the selected market'}."
    )
    stats = salary["periods"].get("annual")
    pay = (
        f"the median disclosed annual salary is {money(stats['median'], salary['currency'])}"
        if stats
        else "salary data is too limited for a median"
    )
    top = ", ".join(n for n, _ in skills["technical"][:3]) or "no clear technical skills"
    return (
        f"{first} Among them {pay}, and the leading skills are {top}; the outlook is {outlook}."
    )


def numbers_supported(text: str, facts: str) -> bool:
    """Reject LLM prose containing a number that is absent from the facts."""

    def extract(value: str) -> set[str]:
        return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", value)}

    return extract(text) <= extract(facts)


def check_report(brief: MarketBrief) -> list[str]:
    """Cross-field checks that a schema alone cannot express."""
    problems = []
    total = brief.run_notes.unique_postings_analysed
    for insight in [*brief.demand, *brief.compensation, *brief.skills]:
        if insight.evidence_count > total:
            problems.append(f"evidence count exceeds postings analysed: {insight.finding}")
    counted = {name for name, _ in brief.metrics.get("skills", {}).get("technical", [])}
    if set(brief.recommendations.top_skills) - counted:
        problems.append("recommended skills are not backed by the skill counts")
    return problems


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
