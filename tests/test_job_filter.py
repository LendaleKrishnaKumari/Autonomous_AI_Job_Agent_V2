
from scoring.job_filter import (
    pre_score_filter_jobs,
    filter_jobs,
)


def create_job(
    title,
    company,
    score=0,
    experience="entry-level",
    description="Python developer position",
    url="",
    location="India",
):
    return {
        "title": title,
        "company": company,
        "description": description,
        "location": location,
        "url": url,
        "match_score": score,
        "match_details": {
            "experience": {
                "experience_category": experience
            }
        },
    }


def test_pre_score_filter_jobs():
    jobs = [
        create_job(
            "Python Developer",
            "Company A",
            url="https://example.com/job1",
        ),
        create_job(
            "Senior AI Engineer",
            "Company B",
            url="https://example.com/job2",
        ),
        create_job(
            "ML Engineer",
            "Company C",
            description="",
            url="https://example.com/job3",
        ),
        create_job(
            "Accountant",
            "Company D",
            url="https://example.com/job4",
        ),
        create_job(
            "Python Developer",
            "Company A",
            url="https://example.com/job1",
        ),
        create_job(
            "Data Scientist",
            "Company E",
            url="https://example.com/job5",
        ),
    ]

    filtered = pre_score_filter_jobs(jobs)

    assert len(filtered) == 2
    assert filtered[0]["title"] == "Python Developer"
    assert filtered[1]["title"] == "Data Scientist"

    urls = [job["url"] for job in filtered]
    assert len(urls) == len(set(urls))


def test_post_score_filter_jobs():
    jobs = [
        create_job(
            "Python Developer",
            "Company A",
            score=85,
        ),
        create_job(
            "Java Developer",
            "Company B",
            score=25,
        ),
        create_job(
            "AI Engineer",
            "Company C",
            score=90,
            experience="senior",
        ),
        create_job(
            "Data Scientist",
            "Company D",
            score=70,
        ),
    ]

    filtered = filter_jobs(jobs)

    assert len(filtered) == 2
    assert filtered[0]["title"] == "Python Developer"
    assert filtered[1]["title"] == "Data Scientist"

    assert all(job["match_score"] >= 40 for job in filtered)
    assert all(
        job["match_details"]["experience"]["experience_category"]
        != "senior"
        for job in filtered
    )


def test_pre_score_filter_empty_input():
    assert pre_score_filter_jobs([]) == []


def test_post_score_filter_empty_input():
    assert filter_jobs([]) == []

def test_personalized_minimum_score_is_applied():
    jobs = [
        create_job("Python Developer", "A", score=65),
        create_job("AI Engineer", "B", score=75),
    ]

    context = {"preferences": {"minimum_score": 70}}

    filtered = filter_jobs(jobs, candidate_context=context)

    assert len(filtered) == 1
    assert filtered[0]["match_score"] == 75


def test_personalized_minimum_score_cannot_lower_default_floor():
    jobs = [
        create_job("Python Developer", "A", score=30),
        create_job("AI Engineer", "B", score=45),
    ]

    context = {"preferences": {"minimum_score": 20}}

    filtered = filter_jobs(jobs, candidate_context=context)

    assert len(filtered) == 1
    assert filtered[0]["match_score"] == 45
