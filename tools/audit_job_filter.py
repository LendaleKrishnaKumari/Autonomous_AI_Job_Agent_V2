from database.db_manager import get_all_jobs
from scoring.job_ranker import rank_jobs
from scoring.job_filter import filter_jobs


def audit_job_filter():

    stored_jobs = [dict(job) for job in get_all_jobs()]

    ranked_jobs = rank_jobs(stored_jobs)
    qualified_jobs = filter_jobs(ranked_jobs)

    qualified_ids = {
        job.get("id")
        for job in qualified_jobs
    }

    rejected_jobs = [
        job for job in ranked_jobs
        if job.get("id") not in qualified_ids
    ]

    print("\n========== FILTER AUDIT ==========\n")

    print(f"Total jobs: {len(ranked_jobs)}")
    print(f"Qualified: {len(qualified_jobs)}")
    print(f"Rejected: {len(rejected_jobs)}")

    print("\n========== TOP 25 RANKED JOBS ==========\n")

    for index, job in enumerate(ranked_jobs[:25], start=1):

        status = (
            "QUALIFIED"
            if job.get("id") in qualified_ids
            else "REJECTED"
        )

        print(
            f"{index}. [{status}] "
            f"{job.get('title')} | "
            f"{job.get('company')} | "
            f"Score: {job.get('match_score')}"
        )


if __name__ == "__main__":
    audit_job_filter()
