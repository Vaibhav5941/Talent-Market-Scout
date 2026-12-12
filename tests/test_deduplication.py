from services.job_processor import process_postings
from services.market_analyzer import analyse_skills, make_batches
from tests.conftest import job
from utils.deduplication import deduplicate


def test_duplicates_by_id_url_and_title_company_location():
    original = job(1, company="Acme Pvt Ltd")
    copies = [job(1), job(2, url=original["url"] + "?se=abc"), job(3, company="ACME")]
    unique, removed = deduplicate([original, *copies])
    assert len(unique) == 1 and removed == 3
    assert unique[0]["url"] == original["url"]
    assert "https://example.invalid/3" in unique[0]["duplicate_urls"]


def test_unknown_employer_needs_identical_text():
    unique, _ = deduplicate([job(1, company="", description="a"),
                             job(2, company="", description="b")])
    assert len(unique) == 2


def test_relevance_and_seniority_filter():
    jobs = [job(1), job(2, title="Senior Data Analyst"), job(3, title="Truck Driver"),
            job(4, title="BI Analyst")]
    kept, stats = process_postings(jobs, "Data Analyst", ["bi analyst"], seniority="Junior")
    assert [j["id"] for j in kept] == ["t1", "t4"] and stats["irrelevant_removed"] == 2


def test_skills_normalised_and_counted_once_per_posting():
    jobs = [job(1, description="Postgres, PostgreSQL, python Python"),
            job(2, description="postgresql; good communication")]
    result = analyse_skills(jobs)
    assert dict(result["technical"]) == {"PostgreSQL": 2, "Python": 1}
    assert result["soft"] == [["Communication", 1]]


def test_skill_boundaries():
    result = analyse_skills([job(1, title="Analyst", description="JavaScript, digital, NoSQL")])
    assert dict(result["technical"]) == {"JavaScript": 1}


def test_more_than_200_postings_are_batched_without_double_counting():
    jobs = [job(i, description="SQL") for i in range(450)]
    assert [len(b) for b in make_batches(jobs)] == [100, 100, 100, 100, 50]
    assert len(make_batches(jobs[:200])) == 1
    result = analyse_skills(jobs + jobs[:30])  # repeated ids across batches
    assert result["batches"] == 5 and result["postings_analysed"] == 450
    assert dict(result["technical"])["SQL"] == 450


def test_llm_suggested_skills_must_appear_in_text():
    result = analyse_skills([job(1, description="uses Looker daily")],
                            extra_technical=["Looker", "Rust"])
    names = dict(result["technical"])
    assert names["Looker"] == 1 and "Rust" not in names
