from services.salary_analyzer import analyse_salaries
from tests.conftest import job


def test_percentiles_and_disclosure():
    jobs = [job(i, salary_min=v, salary_max=v) for i, v in
            enumerate([400_000, 600_000, 800_000, 1_000_000])] + [job(9)]
    result = analyse_salaries(jobs, "in", "INR")
    annual = result["periods"]["annual"]
    assert result["disclosure_rate"] == 80.0
    assert (annual["median"], annual["p25"], annual["p75"]) == (700_000, 550_000, 850_000)
    assert (annual["min"], annual["max"]) == (400_000, 1_000_000)


def test_periods_are_never_mixed_or_converted():
    jobs = [job(1, salary_min=900_000, salary_max=1_100_000),
            job(2, salary_min=40_000, salary_max=50_000, description="40k per month"),
            job(3, salary_min=500, salary_max=600, description="rate per hour"),
            job(4, salary_min=30_000, salary_max=30_000)]
    result = analyse_salaries(jobs, "in", "INR")
    assert result["periods"]["annual"]["median"] == 1_000_000
    assert result["periods"]["monthly"]["median"] == 45_000
    assert result["periods"]["hourly"]["count"] == 1
    assert result["unknown_period_excluded"] == 1


def test_predicted_salaries_are_excluded():
    result = analyse_salaries(
        [job(1, salary_min=900_000, salary_max=900_000, salary_is_predicted=True)], "in", "INR")
    assert result["disclosed_count"] == 0 and result["predicted_excluded"] == 1
    assert result["periods"] == {}


def test_missing_reversed_and_empty():
    result = analyse_salaries([job(1, salary_max=700_000),
                               job(2, salary_min=900_000, salary_max=800_000)], "in", "INR")
    assert result["periods"]["annual"]["min"] == 700_000
    assert result["periods"]["annual"]["p25"] is None
    assert analyse_salaries([], "in", "INR")["disclosure_rate"] == 0.0
