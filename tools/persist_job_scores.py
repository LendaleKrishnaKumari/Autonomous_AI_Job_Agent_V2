"""
Safe Job Score Persistence Pipeline.

Scores only jobs that do not already have a score.
Existing Gemini and fallback scores are preserved.
"""

from database.db_manager import get_all_jobs, update_job_score
from scoring.job_ranker import rank_jobs


def persist_job_scores():
    print("\n========== SAFE JOB SCORE PERSISTENCE ==========\n")

    stored_jobs = [dict(job) for job in get_all_jobs()]

    print(f"Jobs loaded: {len(stored_jobs)}")

    if not stored_jobs:
        print("No jobs found.")
        return

    # Never overwrite existing scoring results.
    unscored_jobs = [
        job for job in stored_jobs
        if job.get("relevance_score") is None
    ]

    skipped_count = len(stored_jobs) - len(unscored_jobs)

    print(f"Already scored (preserved): {skipped_count}")
    print(f"Jobs requiring scores: {len(unscored_jobs)}")

    if not unscored_jobs:
        print("No unscored jobs found. Existing scores were preserved.")
        return

    ranked_jobs = rank_jobs(unscored_jobs)

    updated_count = 0

    for job in ranked_jobs:
        job_id = job.get("id")
        score = job.get("match_score")

        if job_id is None or score is None:
            continue

        breakdown = dict(job.get("match_details") or {})
        breakdown["scoring_method"] = "rule_based"

        update_job_score(
            job_id=job_id,
            relevance_score=score,
            score_breakdown=breakdown,
        )

        updated_count += 1

    print(f"New rule-based scores calculated: {len(ranked_jobs)}")
    print(f"New scores persisted: {updated_count}")
    print(f"Existing scores preserved: {skipped_count}")

    print("\n========== PERSISTENCE COMPLETE ==========\n")


if __name__ == "__main__":
    persist_job_scores()
