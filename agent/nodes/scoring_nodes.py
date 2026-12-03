
import logging

from database import db_manager
from scoring.job_ranker import rank_jobs
from scoring.llm_job_scorer import score_jobs_with_llm

logger = logging.getLogger(__name__)


def persist_scored_jobs(
    scored_jobs: list, user_id: int | None = None
) -> tuple[int, int]:
    """Persist shared jobs and either global or user-specific scores."""

    if user_id is not None:
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("user_id must be a positive integer.")

    jobs_with_hash = [
        job for job in scored_jobs if job.get("job_hash")
    ]

    if not jobs_with_hash:
        return 0, 0

    db_manager.init_db()
    persisted_count = 0
    failed_count = 0

    for job in jobs_with_hash:
        job_hash = job["job_hash"]

        try:
            stored_job = db_manager.get_job_by_hash(job_hash)

            if stored_job is None:
                job_id = db_manager.insert_job(job)

                if job_id is None:
                    stored_job = db_manager.get_job_by_hash(job_hash)
                    if stored_job is None:
                        raise RuntimeError(
                            "Could not retrieve inserted job."
                        )
                    job_id = stored_job["id"]
            else:
                job_id = stored_job["id"]

            score = job.get("match_score")
            if score is None:
                raise ValueError("Job has no match_score.")

            breakdown = dict(job.get("match_details") or {})
            breakdown["scoring_method"] = job.get(
                "scoring_method",
                breakdown.get("scoring_method", "unknown"),
            )

            if user_id is None:
                # Preserve legacy behaviour for non-user workflows.
                db_manager.update_job_score(
                    job_id=job_id,
                    relevance_score=score,
                    score_breakdown=breakdown,
                )
            else:
                # User scores are isolated from shared job records.
                import json

                scoring_version = (
                    job.get("scoring_version")
                    or job.get("scoring_method")
                    or "personalized-v1"
                )

                with db_manager.get_connection() as conn:
                    conn.execute(
                        """
                        INSERT INTO user_job_scores (
                            user_id,
                            job_id,
                            relevance_score,
                            score_breakdown,
                            scoring_version,
                            scored_at
                        )
                        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                        ON CONFLICT(user_id, job_id)
                        DO UPDATE SET
                            relevance_score = excluded.relevance_score,
                            score_breakdown = excluded.score_breakdown,
                            scoring_version = excluded.scoring_version,
                            scored_at = CURRENT_TIMESTAMP
                        """,
                        (
                            user_id,
                            job_id,
                            score,
                            json.dumps(breakdown),
                            scoring_version,
                        ),
                    )

            persisted_count += 1

        except Exception:
            failed_count += 1
            logger.exception(
                "Failed to persist score for job %s",
                job_hash,
            )

    logger.info(
        "Score persistence completed: %d saved, %d failed",
        persisted_count,
        failed_count,
    )

    return persisted_count, failed_count





def score_jobs_node(state: dict) -> dict:
    """Score jobs using the current user's profile when authenticated."""

    try:
        if "pre_filtered_jobs" in state:
            jobs_to_score = state.get("pre_filtered_jobs") or []
        else:
            jobs_to_score = state.get("raw_jobs", [])

        user_id = state.get("user_id")
        candidate_context = state.get("candidate_context")

        if user_id is not None and candidate_context is None:
            raise RuntimeError(
                "Authenticated scoring requires candidate_context. "
                "The profile-loading node must run before scoring."
            )

        if candidate_context is None:
            # Preserve the legacy call signature for existing workflows.
            scored_jobs = score_jobs_with_llm(
                jobs_to_score,
                fallback_ranker=rank_jobs,
            )
        else:
            scored_jobs = score_jobs_with_llm(
                jobs_to_score,
                fallback_ranker=rank_jobs,
                candidate_context=candidate_context,
            )

        logger.info(
            "Scoring completed: %d jobs scored",
            len(scored_jobs),
        )

        warnings = list(state.get("warnings", []))

        if jobs_to_score and not scored_jobs:
            warnings.append("No jobs were successfully scored.")

        if any(
            job.get("scoring_method") == "rule_based_fallback"
            for job in scored_jobs
        ):
            warnings.append(
                "Rule-based fallback scoring was used for "
                "one or more jobs."
            )

        if user_id is None:
            persisted_count, failed_count = persist_scored_jobs(
                scored_jobs
            )
        else:
            persisted_count, failed_count = persist_scored_jobs(
                scored_jobs,
                user_id=user_id,
            )

        if failed_count:
            warnings.append(
                f"Score persistence failed for {failed_count} job(s)."
            )

        if persisted_count:
            logger.info(
                "Persisted scores for %d jobs",
                persisted_count,
            )

        return {
            "scored_jobs": scored_jobs,
            "jobs_scored": len(scored_jobs),
            "warnings": warnings,
        }

    except Exception as error:
        logger.exception("Job scoring node failed")

        return {
            "scored_jobs": [],
            "jobs_scored": 0,
            "errors": state.get("errors", [])
            + [f"Scoring failed: {error}"],
        }
