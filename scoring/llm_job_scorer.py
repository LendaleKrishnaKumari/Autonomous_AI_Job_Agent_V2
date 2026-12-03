
"""Gemini-based job scoring with batching, retries, and rule-based fallback."""

import json
import logging
import time
from pathlib import Path

from google import genai
from google.genai import types

from config import settings
from scoring.job_ranker import rank_jobs

logger = logging.getLogger(__name__)


class GeminiDailyQuotaExhaustedError(RuntimeError):
    """Raised when Gemini's daily request quota is exhausted."""


def _is_daily_quota_exhausted(error):
    """Detect daily Gemini API quota exhaustion."""

    message = str(error).lower()

    quota_markers = (
        "per day limit exceeded",
        "requests per day",
        "quota exceeded for metric",
        "generate_content_free_tier_requests",
        "retry in 22h",
    )

    return any(marker in message for marker in quota_markers)


PROFILE_PATH = (
    settings.PROJECT_ROOT / "candidate" / "profile.json"
)


def load_candidate_context():
    """Load candidate profile and job preferences."""
    with open(PROFILE_PATH, "r", encoding="utf-8") as file:
        profile = json.load(file)

    return {
        "profile": profile,
        "preferences": {
            "roles": profile.get("preferences", {}).get(
                "preferred_roles", []
            ) or [
                "AI Engineer",
                "Machine Learning Engineer",
                "Python Developer",
                "Software Engineer",
                "Data Scientist",
            ],
            "locations": profile.get("preferences", {}).get(
                "preferred_locations", []
            ) or ["India", "Remote"],
            "employment_types": profile.get(
                "preferences", {}
            ).get("employment_types", []),
            "remote_preference": profile.get(
                "preferences", {}
            ).get("remote_preference", "remote") or "remote",
        },
    }


def _job_payload(job, index):
    """Keep the prompt focused and limit description size."""
    description = str(job.get("description") or "")
    description = description[:settings.LLM_MAX_DESCRIPTION_CHARS]

    return {
        "index": index,
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "location": job.get("location", ""),
        "job_type": job.get("job_type", ""),
        "description": description,
        "url": job.get("job_url") or job.get("url", ""),
    }


def _build_prompt(candidate_context, jobs):
    """Build a structured job-matching prompt."""
    profile = candidate_context["profile"]
    preferences = candidate_context["preferences"]

    prompt_data = {
        "candidate_profile": profile,
        "job_preferences": preferences,
        "jobs": jobs,
    }

    return f"""
You are an expert job-candidate matching evaluator.

Evaluate each job against the candidate profile and preferences.

Scoring rules:
- Return a score from 0 to 10.
- 10 means an exceptionally strong match.
- Evaluate skills, role relevance, experience level,
  work mode, and location.
- Consider transferable skills, but do not invent skills
  or experience the candidate does not have.
- Penalize senior or leadership positions when the
  candidate profile does not demonstrate that experience.
- Do not assume missing information is a positive match.
- Evaluate every supplied job independently.
- Preserve each job's integer index exactly.

For each job, provide:
- index
- score
- breakdown with skills, role, experience, work_mode,
  and location scores, each from 0 to 10
- matched_skills
- missing_skills
- explanation

Candidate and job data:
{json.dumps(prompt_data, ensure_ascii=False)}
"""





def _is_retryable_error(error):
    """Identify transient Gemini API errors.

    Temporary rate limits are retryable.
    Daily quota exhaustion is not retryable.
    """

    message = str(error).lower()

    # Daily quota exhaustion cannot be fixed by short retries.
    daily_quota_markers = (
        "per day limit exceeded",
        "requests per day",
        "quota exceeded for metric",
        "generate_content_free_tier_requests",
        "retry in 22h",
    )

    if any(marker in message for marker in daily_quota_markers):
        return False

    # Extract structured HTTP status information.
    status_code = getattr(error, "code", None)

    if status_code is None:
        status_code = getattr(error, "status_code", None)

    if status_code is None:
        response = getattr(error, "response", None)
        status_code = getattr(response, "status_code", None)

    if status_code is not None:
        try:
            status_code = int(status_code)

            if status_code == 429:
                return True

            return status_code in {408, 500, 502, 503, 504}

        except (TypeError, ValueError):
            pass

    permanent_error_markers = (
        "api_key_invalid",
        "invalid api key",
        "unauthorized",
        "permission denied",
        "forbidden",
        "bad request",
        "400",
        "401",
        "403",
    )

    if any(marker in message for marker in permanent_error_markers):
        return False

    retry_markers = (
        "429",
        "resource_exhausted",
        "rate limit",
        "too many requests",
        "408",
        "500",
        "502",
        "503",
        "504",
        "internal server error",
        "service unavailable",
        "deadline exceeded",
        "timeout",
    )

    return any(marker in message for marker in retry_markers)




def _request_gemini(client, prompt):
    """Call Gemini with exponential backoff for transient failures."""
    for attempt in range(settings.LLM_MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                    max_output_tokens=4096,
                ),
            )

            if not response.text:
                raise ValueError("Gemini returned an empty response.")

            return json.loads(response.text)

        except Exception as error:
            if _is_daily_quota_exhausted(error):
                raise GeminiDailyQuotaExhaustedError(
                    "Gemini daily API quota exhausted."
                ) from error
            is_last_attempt = (
                attempt == settings.LLM_MAX_RETRIES - 1
            )

            if is_last_attempt or not _is_retryable_error(error):
                raise

            delay = min(
                settings.LLM_RETRY_BASE_SECONDS * (2 ** attempt),
                settings.LLM_RETRY_MAX_SECONDS,
            )

            logger.warning(
                "Gemini request failed; retrying in %.1f seconds "
                "(attempt %d/%d): %s",
                delay,
                attempt + 1,
                settings.LLM_MAX_RETRIES,
                error,
            )
            time.sleep(delay)

    raise RuntimeError("Gemini request failed after retries.")



def _validate_results(response_data, expected_indices):
    """Validate Gemini output before using its scores."""
    if isinstance(response_data, dict):
        results = response_data.get("results")
    else:
        results = response_data

    if not isinstance(results, list):
        raise ValueError("Gemini response must contain a results list.")

    validated = {}

    required_breakdown_keys = {
        "skills",
        "role",
        "experience",
        "work_mode",
        "location",
    }

    for item in results:
        if not isinstance(item, dict):
            raise ValueError("Invalid result item in Gemini response.")

        index = item.get("index")
        score = item.get("score")

        if isinstance(index, bool) or not isinstance(index, int):
            raise ValueError("Gemini returned an invalid job index.")

        if index not in expected_indices:
            raise ValueError(f"Unexpected job index: {index}")

        if index in validated:
            raise ValueError(f"Duplicate job index: {index}")

        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise ValueError(f"Invalid score for job index {index}.")

        if not 0 <= score <= 10:
            raise ValueError(f"Score out of range for job index {index}.")

        breakdown = item.get("breakdown")

        if not isinstance(breakdown, dict):
            raise ValueError("Invalid score breakdown.")

        if not required_breakdown_keys.issubset(breakdown):
            raise ValueError(
                f"Missing breakdown categories for job index {index}."
            )

        for key in required_breakdown_keys:
            value = breakdown[key]

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not 0 <= value <= 10
            ):
                raise ValueError(
                    f"Invalid breakdown score '{key}' for job {index}."
                )

        for field in ("matched_skills", "missing_skills"):
            if not isinstance(item.get(field), list):
                raise ValueError(
                    f"Invalid {field} for job index {index}."
                )

            if not all(isinstance(skill, str) for skill in item[field]):
                raise ValueError(
                    f"Invalid skill entries for job index {index}."
                )

        if not isinstance(item.get("explanation"), str):
            raise ValueError(
                f"Invalid explanation for job index {index}."
            )

        validated[index] = item

    if set(validated) != set(expected_indices):
        raise ValueError("Gemini did not score every job in the batch.")

    return validated



def _score_batch(client, candidate_context, batch, start_index):
    """Score one batch and return jobs with normalized scores."""
    indexed_jobs = [
        _job_payload(job, start_index + offset)
        for offset, job in enumerate(batch)
    ]

    expected_indices = [
        item["index"] for item in indexed_jobs
    ]

    prompt = _build_prompt(candidate_context, indexed_jobs)
    response_data = _request_gemini(client, prompt)

    results = _validate_results(
        response_data,
        expected_indices,
    )

    scored = []

    for offset, job in enumerate(batch):
        index = start_index + offset
        result = results[index]
        llm_score = float(result["score"])

        scored_job = job.copy()
        scored_job["llm_score"] = round(llm_score, 2)
        scored_job["match_score"] = round(llm_score * 10, 2)
        scored_job["match_details"] = {
            "scoring_method": "gemini",
            "breakdown": result.get("breakdown", {}),
            "matched_skills": result.get("matched_skills", []),
            "missing_skills": result.get("missing_skills", []),
            "explanation": result.get("explanation", ""),
        }
        scored_job["scoring_method"] = "gemini"

        scored.append(scored_job)

    return scored


def _score_batch_with_fallback(
    batch, fallback_ranker, candidate_context=None
):
    """Score a batch using the rule-based fallback."""

    if candidate_context is not None and fallback_ranker is rank_jobs:
        fallback_jobs = fallback_ranker(
            batch, candidate_context=candidate_context
        )
    else:
        # Preserve compatibility with custom callbacks accepting batch only.
        fallback_jobs = fallback_ranker(batch)

    for job in fallback_jobs:
        job["scoring_method"] = "rule_based_fallback"
        job["match_details"] = {
            "scoring_method": "rule_based_fallback",
            "breakdown": job.get("match_details", {}),
            "explanation": (
                "Rule-based scoring used because "
                "Gemini scoring was unavailable."
            ),
        }

    return fallback_jobs


def score_jobs_with_llm(
    jobs, fallback_ranker=None, candidate_context=None
):
    """
    Score jobs using Gemini in batches.

    Explicit candidate_context is used for personalized scoring.
    Legacy calls continue loading the shared profile for Gemini prompts
    and preserve the original fallback callback signature.
    """
    if not jobs:
        return []

    fallback_ranker = fallback_ranker or rank_jobs
    user_context_supplied = candidate_context is not None

    if not settings.GEMINI_API_KEY:
        logger.warning(
            "GEMINI_API_KEY is not configured. "
            "Using rule-based scoring."
        )

        if user_context_supplied and fallback_ranker is rank_jobs:
            return fallback_ranker(
                jobs, candidate_context=candidate_context
            )

        return fallback_ranker(jobs)

    try:
        prompt_context = (
            candidate_context
            if user_context_supplied
            else load_candidate_context()
        )
        client = genai.Client(api_key=settings.GEMINI_API_KEY)

    except Exception:
        logger.exception(
            "Could not initialize Gemini or load candidate profile."
        )

        if user_context_supplied and fallback_ranker is rank_jobs:
            return fallback_ranker(
                jobs, candidate_context=candidate_context
            )

        return fallback_ranker(jobs)

    scored_jobs = []
    gemini_quota_exhausted = False

    try:
        for start in range(0, len(jobs), settings.LLM_BATCH_SIZE):
            batch = jobs[start:start + settings.LLM_BATCH_SIZE]

            fallback_context = (
                candidate_context if user_context_supplied else None
            )

            if gemini_quota_exhausted:
                logger.warning(
                    "Using rule-based scoring for batch %d-%d "
                    "because Gemini daily quota is exhausted.",
                    start + 1,
                    start + len(batch),
                )

                scored_jobs.extend(
                    _score_batch_with_fallback(
                        batch, fallback_ranker, fallback_context
                    )
                )
                continue

            try:
                batch_scores = _score_batch(
                    client,
                    prompt_context,
                    batch,
                    start,
                )

                scored_jobs.extend(batch_scores)

                logger.info(
                    "Gemini scored batch: %d-%d",
                    start + 1,
                    start + len(batch),
                )

            except GeminiDailyQuotaExhaustedError:
                gemini_quota_exhausted = True

                logger.warning(
                    "Gemini daily quota exhausted. "
                    "Switching remaining batches to rule-based scoring."
                )

                scored_jobs.extend(
                    _score_batch_with_fallback(
                        batch, fallback_ranker, fallback_context
                    )
                )

            except Exception:
                logger.warning(
                    "Gemini scoring failed for batch starting at %d. "
                    "Using rule-based fallback for this batch.",
                    start,
                    exc_info=True,
                )

                scored_jobs.extend(
                    _score_batch_with_fallback(
                        batch, fallback_ranker, fallback_context
                    )
                )

    finally:
        try:
            client.close()
        except Exception:
            logger.debug("Gemini client close failed.", exc_info=True)

    scored_jobs.sort(
        key=lambda job: job.get("match_score", 0),
        reverse=True,
    )

    return scored_jobs[:settings.LLM_TOP_N]
