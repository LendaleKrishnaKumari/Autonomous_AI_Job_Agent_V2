
from intelligence.job_recommendation_engine import rank_jobs_by_intelligence


def test_jobs_are_ranked_by_intelligence_score(monkeypatch):
    jobs = [
        {"id": 1, "title": "Job A"},
        {"id": 2, "title": "Job B"},
        {"id": 3, "title": "Job C"},
    ]

    scores = {
        1: 60,
        2: 90,
        3: 75,
    }

    def mock_analyze_single_job(job, candidate_context):
        return {
            "job": job.copy(),
            "job_fit": {"overall_score": scores[job["id"]]},
        }

    monkeypatch.setattr(
        "intelligence.job_recommendation_engine.analyze_single_job",
        mock_analyze_single_job,
    )

    result = rank_jobs_by_intelligence(jobs, {})

    assert [item["job"]["id"] for item in result] == [2, 3, 1]
    assert [
        item["job_fit"]["overall_score"] for item in result
    ] == [90, 75, 60]


def test_all_jobs_are_returned(monkeypatch):
    jobs = [{"id": 1}, {"id": 2}, {"id": 3}]

    def mock_analyze_single_job(job, candidate_context):
        return {
            "job": job.copy(),
            "job_fit": {"overall_score": 50},
        }

    monkeypatch.setattr(
        "intelligence.job_recommendation_engine.analyze_single_job",
        mock_analyze_single_job,
    )

    result = rank_jobs_by_intelligence(jobs, {})

    assert len(result) == len(jobs)


def test_original_jobs_are_not_modified(monkeypatch):
    jobs = [
        {"id": 1, "title": "Job A"},
        {"id": 2, "title": "Job B"},
    ]

    original_jobs = [job.copy() for job in jobs]

    def mock_analyze_single_job(job, candidate_context):
        return {
            "job": job.copy(),
            "job_fit": {"overall_score": 70},
        }

    monkeypatch.setattr(
        "intelligence.job_recommendation_engine.analyze_single_job",
        mock_analyze_single_job,
    )

    rank_jobs_by_intelligence(jobs, {})

    assert jobs == original_jobs


def test_equal_scores_preserve_original_order(monkeypatch):
    jobs = [{"id": 1}, {"id": 2}, {"id": 3}]

    def mock_analyze_single_job(job, candidate_context):
        return {
            "job": job.copy(),
            "job_fit": {"overall_score": 80},
        }

    monkeypatch.setattr(
        "intelligence.job_recommendation_engine.analyze_single_job",
        mock_analyze_single_job,
    )

    result = rank_jobs_by_intelligence(jobs, {})

    assert [item["job"]["id"] for item in result] == [1, 2, 3]


def test_empty_job_list_returns_empty_list():
    result = rank_jobs_by_intelligence([], {})

    assert result == []
