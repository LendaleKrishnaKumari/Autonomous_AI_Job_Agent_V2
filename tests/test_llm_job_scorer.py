
import json
from unittest.mock import MagicMock, patch

import pytest

from scoring import llm_job_scorer as scorer


def valid_gemini_result(index=0, score=8.5):
    return {
        "index": index,
        "score": score,
        "breakdown": {
            "skills": 9,
            "role": 8,
            "experience": 8,
            "work_mode": 9,
            "location": 8,
        },
        "matched_skills": ["Python"],
        "missing_skills": ["Docker"],
        "explanation": "Good match",
    }

def test_validate_results_accepts_valid_response():
    response = {
    "results": [valid_gemini_result()]
    }

    result = scorer._validate_results(response, [0])

    assert result[0]["score"] == 8.5


def test_validate_results_rejects_missing_job():
    response = {
        "results": [valid_gemini_result(index=0)]
    }

    with pytest.raises(ValueError, match="every job"):
        scorer._validate_results(response, [0, 1])


@pytest.mark.parametrize("invalid_score", [-1, 10.1, "8", True])
def test_validate_results_rejects_invalid_score(invalid_score):
    response = {
        "results": [
            {"index": 0, "score": invalid_score}
        ]
    }

    with pytest.raises(ValueError):
        scorer._validate_results(response, [0])


def test_validate_results_rejects_unexpected_index():
    response = {
        "results": [
            {"index": 5, "score": 8}
        ]
    }

    with pytest.raises(ValueError, match="Unexpected job index"):
        scorer._validate_results(response, [0])


def test_score_batch_normalizes_score_to_100():
    jobs = [
        {
            "title": "Python Developer",
            "description": "Python API development",
            "job_url": "https://example.com/job/1",
        }
    ]

    response = {
    "results": [valid_gemini_result()]
    }

    with patch.object(
        scorer,
        "_request_gemini",
        return_value=response,
    ):
        result = scorer._score_batch(
            MagicMock(),
            {"profile": {}, "preferences": {}},
            jobs,
            0,
        )

    assert len(result) == 1
    assert result[0]["llm_score"] == 8.5
    assert result[0]["match_score"] == 85.0
    assert result[0]["scoring_method"] == "gemini"
    assert result[0]["match_details"]["matched_skills"] == ["Python"]


def test_request_gemini_retries_rate_limit():
    client = MagicMock()

    failed_response = RuntimeError("429 rate limit exceeded")
    successful_response = MagicMock()
    successful_response.text = json.dumps({"results": []})

    client.models.generate_content.side_effect = [
        failed_response,
        successful_response,
    ]

    with patch.object(scorer.settings, "LLM_MAX_RETRIES", 2), \
         patch.object(scorer.settings, "LLM_RETRY_BASE_SECONDS", 0), \
         patch.object(scorer.time, "sleep") as mock_sleep:

        result = scorer._request_gemini(client, "test prompt")

    assert result == {"results": []}
    assert client.models.generate_content.call_count == 2
    mock_sleep.assert_called_once_with(0)



def test_request_gemini_uses_exponential_backoff():
    client = MagicMock()

    successful_response = MagicMock()
    successful_response.text = json.dumps({"results": []})

    client.models.generate_content.side_effect = [
        RuntimeError("503 service unavailable"),
        RuntimeError("503 service unavailable"),
        successful_response,
    ]

    with patch.object(scorer.settings, "LLM_MAX_RETRIES", 3), \
         patch.object(scorer.settings, "LLM_RETRY_BASE_SECONDS", 2), \
         patch.object(scorer.settings, "LLM_RETRY_MAX_SECONDS", 30), \
         patch.object(scorer.time, "sleep") as mock_sleep:

        result = scorer._request_gemini(client, "test prompt")

    assert result == {"results": []}
    assert client.models.generate_content.call_count == 3
    assert [call.args[0] for call in mock_sleep.call_args_list] == [
        2, 4
    ]


def test_request_gemini_respects_maximum_retry_delay():
    client = MagicMock()

    successful_response = MagicMock()
    successful_response.text = json.dumps({"results": []})

    client.models.generate_content.side_effect = [
        RuntimeError("429 rate limit exceeded"),
        RuntimeError("429 rate limit exceeded"),
        RuntimeError("429 rate limit exceeded"),
        successful_response,
    ]

    with patch.object(scorer.settings, "LLM_MAX_RETRIES", 4), \
         patch.object(scorer.settings, "LLM_RETRY_BASE_SECONDS", 10), \
         patch.object(scorer.settings, "LLM_RETRY_MAX_SECONDS", 12), \
         patch.object(scorer.time, "sleep") as mock_sleep:

        result = scorer._request_gemini(client, "test prompt")

    assert result == {"results": []}
    assert client.models.generate_content.call_count == 4
    assert [call.args[0] for call in mock_sleep.call_args_list] == [
        10, 12, 12
    ]


def test_request_gemini_does_not_retry_non_retryable_error():
    client = MagicMock()
    client.models.generate_content.side_effect = ValueError(
        "Invalid request"
    )

    with patch.object(scorer.settings, "LLM_MAX_RETRIES", 3):
        with pytest.raises(ValueError, match="Invalid request"):
            scorer._request_gemini(client, "test prompt")

    assert client.models.generate_content.call_count == 1


def test_request_gemini_rejects_empty_response():
    client = MagicMock()
    response = MagicMock()
    response.text = ""

    client.models.generate_content.return_value = response

    with pytest.raises(ValueError, match="empty response"):
        scorer._request_gemini(client, "test prompt")

    assert client.models.generate_content.call_count == 1


def test_request_gemini_rejects_malformed_json():
    client = MagicMock()
    response = MagicMock()
    response.text = '{"results": [invalid json]}'

    client.models.generate_content.return_value = response

    with pytest.raises(json.JSONDecodeError):
        scorer._request_gemini(client, "test prompt")

    assert client.models.generate_content.call_count == 1


def test_invalid_api_key_is_not_retryable():
    error = RuntimeError("400 API_KEY_INVALID")

    assert scorer._is_retryable_error(error) is False


def test_structured_rate_limit_error_is_retryable():
    error = RuntimeError("Rate limit exceeded")
    error.status_code = 429

    assert scorer._is_retryable_error(error) is True


def test_score_jobs_uses_rule_based_fallback_without_api_key():
    jobs = [{"title": "Python Developer"}]
    expected = [{"title": "Python Developer", "match_score": 80}]

    with patch.object(scorer.settings, "GEMINI_API_KEY", ""), \
         patch.object(
             scorer,
             "rank_jobs",
             return_value=expected,
         ) as mock_rank:

        result = scorer.score_jobs_with_llm(jobs)

    mock_rank.assert_called_once_with(jobs)
    assert result == expected


def test_score_jobs_falls_back_when_batch_fails():
    jobs = [
        {"title": "Python Developer"},
        {"title": "AI Engineer"},
    ]

    fallback_result = [
        {"title": "Python Developer", "match_score": 80},
        {"title": "AI Engineer", "match_score": 75},
    ]

    fake_client = MagicMock()

    with patch.object(scorer.settings, "GEMINI_API_KEY", "test-key"), \
         patch.object(
             scorer,
             "load_candidate_context",
             return_value={"profile": {}, "preferences": {}},
         ), \
         patch.object(
             scorer.genai,
             "Client",
             return_value=fake_client,
         ), \
         patch.object(
             scorer,
             "_score_batch",
             side_effect=RuntimeError("Simulated Gemini failure"),
         ), \
         patch.object(
             scorer,
             "rank_jobs",
             return_value=fallback_result,
         ) as mock_rank:

        result = scorer.score_jobs_with_llm(jobs)

    mock_rank.assert_called_once_with(jobs)
    assert len(result) == 2
    assert all(
        job["scoring_method"] == "rule_based_fallback"
        for job in result
    )
    fake_client.close.assert_called_once()


def test_score_jobs_falls_back_on_invalid_gemini_response():
    jobs = [{"title": "Python Developer"}]

    invalid_response = {
        "results": [
            {
                "index": 0,
                "score": 8.5,
                "breakdown": {"skills": 9},
                "matched_skills": ["Python"],
                "missing_skills": [],
                "explanation": "Good match",
            }
        ]
    }

    fallback_result = [
        {"title": "Python Developer", "match_score": 80}
    ]

    fake_client = MagicMock()

    with patch.object(scorer.settings, "GEMINI_API_KEY", "test-key"), \
         patch.object(
             scorer,
             "load_candidate_context",
             return_value={"profile": {}, "preferences": {}},
         ), \
         patch.object(
             scorer.genai,
             "Client",
             return_value=fake_client,
         ), \
         patch.object(
             scorer,
             "_request_gemini",
             return_value=invalid_response,
         ), \
         patch.object(
             scorer,
             "rank_jobs",
             return_value=fallback_result,
         ) as mock_rank:

        result = scorer.score_jobs_with_llm(jobs)

    mock_rank.assert_called_once_with(jobs)

    assert len(result) == 1
    assert result[0]["scoring_method"] == "rule_based_fallback"
    fake_client.close.assert_called_once()


def test_score_jobs_processes_batches():
    jobs = [
        {"title": f"Job {index}"}
        for index in range(5)
    ]

    fake_client = MagicMock()

    def fake_score_batch(client, context, batch, start_index):
        return [
            {
                **job,
                "match_score": 80,
                "scoring_method": "gemini",
            }
            for job in batch
        ]

    with patch.object(scorer.settings, "GEMINI_API_KEY", "test-key"), \
         patch.object(scorer.settings, "LLM_BATCH_SIZE", 2), \
         patch.object(scorer.settings, "LLM_TOP_N", 50), \
         patch.object(
             scorer,
             "load_candidate_context",
             return_value={"profile": {}, "preferences": {}},
         ), \
         patch.object(
             scorer.genai,
             "Client",
             return_value=fake_client,
         ), \
         patch.object(
             scorer,
             "_score_batch",
             side_effect=fake_score_batch,
         ) as mock_batch:

        result = scorer.score_jobs_with_llm(jobs)

    assert len(result) == 5
    assert mock_batch.call_count == 3
    assert [call.args[3] for call in mock_batch.call_args_list] == [
        0, 2, 4
    ]
    fake_client.close.assert_called_once()


def test_end_to_end_scoring_with_real_candidate_profile():
    """Test the real scoring flow without making an API request."""

    from agent.nodes.scoring_nodes import score_jobs_node

    jobs = [
        {
            "title": "Junior Python AI Engineer",
            "company": "Example Technologies",
            "location": "India - Remote",
            "job_type": "Full-time",
            "job_url": "https://example.com/jobs/python-ai-engineer",
            "description": (
                "Looking for an entry-level Python developer "
                "with knowledge of Machine Learning, NLP, "
                "LLMs, RAG, SQL and REST APIs. "
                "Candidates should have Python programming "
                "skills and interest in AI application development."
            ),
        }
    ]

    mock_response = {
        "results": [
            {
                "index": 0,
                "score": 8.8,
                "breakdown": {
                    "skills": 9,
                    "role": 9,
                    "experience": 9,
                    "work_mode": 9,
                    "location": 8,
                },
                "matched_skills": [
                    "Python",
                    "Machine Learning",
                    "NLP",
                    "LLMs",
                    "RAG",
                    "SQL",
                ],
                "missing_skills": [
                    "REST API",
                ],
                "explanation": (
                    "Strong match for an entry-level AI "
                    "engineering role."
                ),
            }
        ]
    }

    fake_client = MagicMock()

    with patch.object(
        scorer.settings,
        "GEMINI_API_KEY",
        "mock-test-key",
    ), patch.object(
        scorer.genai,
        "Client",
        return_value=fake_client,
    ), patch.object(
        scorer,
        "_request_gemini",
        return_value=mock_response,
    ) as mock_request:

        result = score_jobs_node({
            "raw_jobs": jobs,
            "warnings": [],
            "errors": [],
        })

    assert result["jobs_scored"] == 1

    scored_job = result["scored_jobs"][0]

    assert scored_job["llm_score"] == 8.8
    assert scored_job["match_score"] == 88.0
    assert scored_job["scoring_method"] == "gemini"

    assert "Python" in (
        scored_job["match_details"]["matched_skills"]
    )

    assert scored_job["match_details"]["explanation"]

    prompt = mock_request.call_args.args[1]

    assert "Electronics and Communication Engineering" in prompt
    assert "Machine Learning" in prompt
    assert "Vasavi College of Engineering" in prompt

    fake_client.close.assert_called_once()



def test_score_jobs_stops_gemini_after_daily_quota_exhaustion():
    """Remaining batches must use fallback after daily quota exhaustion."""

    jobs = [
        {"title": f"Job {index}"}
        for index in range(5)
    ]

    fake_client = MagicMock()

    quota_error = scorer.GeminiDailyQuotaExhaustedError(
        "Gemini daily API quota exhausted."
    )

    def fake_fallback(batch):
        return [
            {
                **job,
                "match_score": 70,
            }
            for job in batch
        ]

    with patch.object(scorer.settings, "GEMINI_API_KEY", "test-key"), \
         patch.object(scorer.settings, "LLM_BATCH_SIZE", 2), \
         patch.object(scorer.settings, "LLM_TOP_N", 50), \
         patch.object(
             scorer,
             "load_candidate_context",
             return_value={"profile": {}, "preferences": {}},
         ), \
         patch.object(
             scorer.genai,
             "Client",
             return_value=fake_client,
         ), \
         patch.object(
             scorer,
             "_score_batch",
             side_effect=quota_error,
         ) as mock_batch:

        result = scorer.score_jobs_with_llm(
            jobs,
            fallback_ranker=fake_fallback,
        )

    # Gemini must only be called for the first batch.
    assert mock_batch.call_count == 1

    # All five jobs must still be scored.
    assert len(result) == 5

    # Every job must use rule-based fallback.
    assert all(
        job["scoring_method"] == "rule_based_fallback"
        for job in result
    )

    fake_client.close.assert_called_once()
