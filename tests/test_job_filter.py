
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

def test_pre_filter_rejects_five_or_more_years_requirements():
    jobs = [
        create_job("Python Developer", "A", description="Requires 5+ years of experience"),
        create_job("AI Engineer", "B", description="Minimum 5 years experience required"),
        create_job("ML Engineer", "C", description="At least 6 years of relevant experience"),
        create_job("Data Scientist", "D", description="Requires 3-5 years of experience"),
        create_job("Python Developer", "E", description="Requires 2 years of experience"),
    ]

    filtered = pre_score_filter_jobs(jobs)

    assert [job["company"] for job in filtered] == ["D", "E"]


def test_pre_filter_rejects_cto_title():
    jobs = [
        create_job("CTO - AI Platform", "A"),
        create_job("Python Developer", "B"),
    ]

    filtered = pre_score_filter_jobs(jobs)

    assert [job["company"] for job in filtered] == ["B"]


def test_pre_filter_blacklist_is_configurable(monkeypatch):
    import scoring.job_filter as job_filter

    monkeypatch.setattr(job_filter, "BLACKLIST_KEYWORDS", ["staffing agency"])
    jobs = [
        create_job("Python Developer", "A", description="Role advertised by a staffing agency"),
        create_job("AI Engineer", "B", description="Direct company hiring"),
    ]

    filtered = job_filter.pre_score_filter_jobs(jobs)

    assert [job["company"] for job in filtered] == ["B"]


def test_pre_filter_whitelist_adds_relevant_title(monkeypatch):
    import scoring.job_filter as job_filter

    monkeypatch.setattr(job_filter, "WHITELIST_TITLE_KEYWORDS", ["business intelligence"])
    jobs = [
        create_job("Business Intelligence Analyst", "A"),
        create_job("Accountant", "B"),
    ]

    filtered = job_filter.pre_score_filter_jobs(jobs)

    assert [job["company"] for job in filtered] == ["A"]


def test_pre_filter_hard_exclusions_override_whitelist(monkeypatch):
    import scoring.job_filter as job_filter

    monkeypatch.setattr(job_filter, "WHITELIST_TITLE_KEYWORDS", ["cto", "senior", "business intelligence"])
    jobs = [
        create_job("Senior Business Intelligence Engineer", "A"),
        create_job("CTO - Data Platform", "B"),
        create_job("Business Intelligence Analyst", "C"),
    ]

    filtered = job_filter.pre_score_filter_jobs(jobs)

    assert [job["company"] for job in filtered] == ["C"]




def test_filter_jobs_enforces_allowed_experience_levels():
    from scoring import job_filter

    categories = [
        "entry-level",
        "fresher",
        "junior",
        "graduate",
        "intern",
        "mid-level",
        "senior",
        "unspecified",
    ]

    jobs = [
        {
            "title": f"Test Job {category}",
            "match_score": 80,
            "match_details": {
                "experience": {
                    "experience_category": category
                }
            },
        }
        for category in categories
    ]

    result = job_filter.filter_jobs(jobs)
    kept_categories = {
        job["match_details"]["experience"]["experience_category"]
        for job in result
    }

    assert kept_categories == {
        "entry-level",
        "fresher",
        "junior",
        "graduate",
        "intern",
        "unspecified",
    }
