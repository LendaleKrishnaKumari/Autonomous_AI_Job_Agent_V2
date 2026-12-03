
from database.db_manager import get_all_jobs
from intelligence.intelligence_engine import (
    load_candidate_context,
    analyze_single_job,
)


def main():
    jobs = [dict(job) for job in get_all_jobs()]
    candidate_context = load_candidate_context()

    results = []

    for job in jobs:
        result = analyze_single_job(job, candidate_context)
        results.append(result)

    statuses = {
        "Eligible": 0,
        "Ineligible": 0,
        "Uncertain": 0,
        "Not Specified": 0,
    }

    for result in results:
        eligibility = result.get("location_eligibility", {})
        status = eligibility.get("status", "Not Specified")

        statuses[status] = statuses.get(status, 0) + 1

    print("\n========== LOCATION ELIGIBILITY VERIFICATION ==========\n")
    print(f"Total jobs analyzed: {len(results)}")

    for status, count in statuses.items():
        print(f"{status}: {count}")

    print("\n========== SAMPLE JOB ASSESSMENTS ==========\n")

    for result in results[:10]:
        job = result["job"]
        eligibility = result["location_eligibility"]

        print(f"Job: {job['title']}")
        print(f"Company: {job['company']}")
        print(f"Location: {job['location']}")
        print(f"Technical Fit: {result['job_fit']['overall_score']}")
        print(f"Eligibility: {eligibility['status']}")
        print(f"Reason: {eligibility['reason']}")
        print("-" * 60)


if __name__ == "__main__":
    main()
