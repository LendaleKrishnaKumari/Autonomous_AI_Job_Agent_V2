"""
Database -> Job Scoring -> Ranking -> Filtering pipeline.

Reads existing jobs from SQLite and processes them
using the scoring system without modifying the database.
"""

from database.db_manager import get_all_jobs
from scoring.job_ranker import rank_jobs
from scoring.job_filter import filter_jobs


def run_job_scoring_pipeline():
    """Score, rank, and filter all jobs stored in the database."""

    print("\n========== JOB SCORING PIPELINE ==========\n")

    # Step 1: Fetch jobs from database
    stored_jobs = get_all_jobs()

    jobs = [dict(job) for job in stored_jobs]

    print(f"Jobs loaded from database: {len(jobs)}")

    if not jobs:
        print("No jobs found.")
        return []

    # Step 2: Score and rank jobs
    ranked_jobs = rank_jobs(jobs)

    print(f"Jobs scored: {len(ranked_jobs)}")

    # Step 3: Filter jobs
    qualified_jobs = filter_jobs(ranked_jobs)

    print(f"Qualified jobs: {len(qualified_jobs)}")

    # Step 4: Display top qualified jobs
    print("\n========== TOP MATCHES ==========\n")

    for index, job in enumerate(qualified_jobs[:10], start=1):
        print(
            f"{index}. {job.get('title', 'Unknown Title')} | "
            f"{job.get('company', 'Unknown Company')} | "
            f"Score: {job.get('match_score', 0)}/100"
        )

    print("\n========== PIPELINE COMPLETE ==========\n")

    return qualified_jobs


if __name__ == "__main__":
    run_job_scoring_pipeline()
