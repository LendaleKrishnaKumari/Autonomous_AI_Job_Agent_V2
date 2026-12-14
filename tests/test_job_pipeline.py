from scoring.job_pipeline import process_jobs


def test_job_pipeline():

    jobs = [
        {
            "title": "AI Engineer",
            "description": (
                "Python Machine Learning Artificial Intelligence SQL NLP "
                "LangChain Git REST API. Entry-level remote in India."
            ),
            "location": "India",
            "company": "Company A",
            "url": "https://example.com/job1",
        },
        {
            "title": "Machine Learning Engineer",
            "description": (
                "Python Machine Learning NLP SQL LangChain. "
                "Entry-level fully remote."
            ),
            "location": "India",
            "company": "Company B",
            "url": "https://example.com/job2",
        },
        {
            "title": "Software Engineer",
            "description": "Mid-level Java developer with SQL. Hybrid work in Hyderabad.",
            "location": "Hyderabad",
            "company": "Company C",
            "url": "https://example.com/job3",
        },
        {
            "title": "Hardware Design Engineer",
            "description": (
                "Senior FPGA engineer requiring 10 years experience. "
                "On-site position in USA."
            ),
            "location": "USA",
            "company": "Company D",
            "url": "https://example.com/job4",
        },
        {
            "title": "Python Developer",
            "description": "",
            "location": "India",
            "company": "Company E",
            "url": "https://example.com/job5",
        },
        {
            "title": "AI Engineer",
            "description": (
                "Python Machine Learning Artificial Intelligence SQL NLP "
                "LangChain Git REST API. Entry-level remote in India."
            ),
            "location": "India",
            "company": "Company A",
            "url": "https://example.com/job1",
        },
    ]

    results = process_jobs(jobs)

    print("\n========== COMPLETE JOB PIPELINE ==========\n")

    for index, job in enumerate(results, start=1):
        print(
            f"{index}. {job['title']} | "
            f"{job['company']} | "
            f"Score: {job['match_score']}/100"
        )

    # Final output validation
    assert len(results) == 2

    # Verify descending score order
    scores = [job["match_score"] for job in results]
    assert scores == sorted(scores, reverse=True)

    # Verify minimum score threshold
    assert all(score >= 40 for score in scores)

    # Verify duplicate removal
    urls = [job["url"] for job in results]
    assert len(urls) == len(set(urls))

    # Verify invalid jobs are removed
    assert all(job["description"] for job in results)

    # Verify only allowed experience categories (or unspecified) remain
    from config.job_filters import ALLOWED_EXPERIENCE_LEVELS

    allowed_categories = {
        level.lower().replace("_", "-")
        for level in ALLOWED_EXPERIENCE_LEVELS
    } | {"unspecified"}

    assert all(
        job["match_details"]["experience"]["experience_category"]
        .lower().replace("_", "-") in allowed_categories
        for job in results
    )

    print("\nAll end-to-end pipeline tests passed!")


if __name__ == "__main__":
    test_job_pipeline()
