from unittest.mock import Mock

from tools import persist_job_scores as persistence


def test_existing_scores_are_preserved(monkeypatch):
    jobs = [
        {
            "id": 1,
            "relevance_score": 85,
            "score_breakdown": '{"scoring_method": "gemini"}',
        },
        {
            "id": 2,
            "relevance_score": 60,
            "score_breakdown": '{"scoring_method": "rule_based_fallback"}',
        },
    ]

    rank_mock = Mock()
    update_mock = Mock()

    monkeypatch.setattr(persistence, "get_all_jobs", lambda: jobs)
    monkeypatch.setattr(persistence, "rank_jobs", rank_mock)
    monkeypatch.setattr(persistence, "update_job_score", update_mock)

    persistence.persist_job_scores()

    rank_mock.assert_not_called()
    update_mock.assert_not_called()


def test_only_unscored_jobs_are_ranked_and_saved(monkeypatch):
    jobs = [
        {
            "id": 1,
            "relevance_score": 85,
            "score_breakdown": '{"scoring_method": "gemini"}',
        },
        {
            "id": 2,
            "relevance_score": None,
            "title": "Python Developer",
        },
    ]

    ranked_result = [
        {
            "id": 2,
            "match_score": 72,
            "match_details": {"skills": 30, "title": 20},
        }
    ]

    rank_mock = Mock(return_value=ranked_result)
    update_mock = Mock()

    monkeypatch.setattr(persistence, "get_all_jobs", lambda: jobs)
    monkeypatch.setattr(persistence, "rank_jobs", rank_mock)
    monkeypatch.setattr(persistence, "update_job_score", update_mock)

    persistence.persist_job_scores()

    rank_mock.assert_called_once_with([jobs[1]])

    update_mock.assert_called_once_with(
        job_id=2,
        relevance_score=72,
        score_breakdown={
            "skills": 30,
            "title": 20,
            "scoring_method": "rule_based",
        },
    )


def test_empty_database_does_not_score(monkeypatch):
    rank_mock = Mock()
    update_mock = Mock()

    monkeypatch.setattr(persistence, "get_all_jobs", lambda: [])
    monkeypatch.setattr(persistence, "rank_jobs", rank_mock)
    monkeypatch.setattr(persistence, "update_job_score", update_mock)

    persistence.persist_job_scores()

    rank_mock.assert_not_called()
    update_mock.assert_not_called()
