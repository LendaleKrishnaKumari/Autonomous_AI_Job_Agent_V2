from scoring.job_ranker import rank_jobs


def test_job_ranking():

    jobs = [
        {
            "title": "AI Engineer",
            "description": (
                "Python Machine Learning Artificial Intelligence SQL NLP "
                "LangChain Git REST API. Entry-level remote in India."
            ),
            "location": "India",
            "company": "Company A",
        },
        {
            "title": "Machine Learning Engineer",
            "description": (
                "Python Machine Learning NLP SQL LangChain. "
                "Entry-level fully remote."
            ),
            "location": "India",
            "company": "Company B",
        },
        {
            "title": "Software Engineer",
            "description": "Mid-level Java developer with SQL. Hybrid work in Hyderabad.",
            "location": "Hyderabad",
            "company": "Company C",
        },
        {
            "title": "Hardware Design Engineer",
            "description": (
                "Senior FPGA engineer requiring 10 years experience. "
                "On-site position in USA."
            ),
            "location": "USA",
            "company": "Company D",
        },
    ]

    ranked = rank_jobs(jobs)

    print("\n========== JOB RANKING RESULTS ==========\n")

    for index, job in enumerate(ranked, start=1):
        print(
            f"{index}. {job['title']} | "
            f"{job['company']} | "
            f"Score: {job['match_score']}/100"
        )

    # Verify descending order
    scores = [job["match_score"] for job in ranked]

    assert scores == sorted(scores, reverse=True)

    # Verify all jobs are returned
    assert len(ranked) == len(jobs)

    # Verify scoring information exists
    for job in ranked:
        assert "match_score" in job
        assert "match_details" in job

    print("\nAll ranking tests passed!")


if __name__ == "__main__":
    test_job_ranking()
