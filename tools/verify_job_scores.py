import json

from database.db_manager import fetch_all


def verify_job_scores():

    rows = fetch_all(
        """
        SELECT id, title, relevance_score, score_breakdown
        FROM jobs
        ORDER BY relevance_score DESC
        """
    )

    total_jobs = len(rows)
    missing_scores = 0
    invalid_json = 0

    for job in rows:

        if job["relevance_score"] is None:
            missing_scores += 1

        try:
            json.loads(job["score_breakdown"])
        except (TypeError, json.JSONDecodeError):
            invalid_json += 1

    valid_scores = total_jobs - missing_scores

    print("\n========== SCORE VERIFICATION ==========\n")
    print(f"Total jobs: {total_jobs}")
    print(f"Jobs with scores: {valid_scores}")
    print(f"Missing scores: {missing_scores}")
    print(f"Invalid score breakdown JSON: {invalid_json}")

    if missing_scores == 0 and invalid_json == 0:
        print("\nVERIFICATION PASSED")
    else:
        print("\nVERIFICATION FAILED")

    print("\n========== TOP 5 DATABASE SCORES ==========\n")

    for index, job in enumerate(rows[:5], start=1):
        print(
            f"{index}. {job['title']} | "
            f"Score: {job['relevance_score']}/100"
        )


if __name__ == "__main__":
    verify_job_scores()
