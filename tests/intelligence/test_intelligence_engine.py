from intelligence.intelligence_engine import analyze_single_job


def test_analyze_single_job_includes_decision_explanation():
    job = {
        "id": 1,
        "title": "Python Developer",
        "company": "Test Company",
        "location": "India",
        "source": "test",
        "job_url": "https://example.com/job",
        "description": (
            "Python developer role. "
            "Remote work available."
        ),
    }

    candidate_context = {
        "education": {
            "degree": "B.Tech",
            "branch": "Electronics and Communication Engineering",
            "education_level": "Undergraduate",
        },
        "skills": {
            "programming": ["Python"],
        },
        "certifications": [],
        "projects": [],
        "candidate_years": 0.0,
        "work_authorization": {
            "authorized_countries": ["India"],
            "requires_sponsorship_outside_authorized_countries": True,
        },
    }

    result = analyze_single_job(job, candidate_context)

    assert "decision_explanation" in result

    explanation = result["decision_explanation"]

    assert explanation["status"] == result["location_eligibility"]["status"]
    assert explanation["summary"]
    assert isinstance(explanation["evidence_found"], list)
    assert isinstance(explanation["missing_evidence"], list)
    assert isinstance(explanation["recommended_actions"], list)


def test_analyze_single_job_preserves_existing_report_fields():
    job = {
        "id": 2,
        "title": "AI Engineer",
        "company": "Example Company",
        "location": "India",
        "source": "test",
        "job_url": "https://example.com/ai-job",
        "description": "AI Engineer with Python and Machine Learning skills.",
    }

    candidate_context = {
        "education": {
            "degree": "B.Tech",
            "branch": "Electronics and Communication Engineering",
            "education_level": "Undergraduate",
        },
        "skills": {
            "programming": ["Python"],
            "ai_ml": ["Machine Learning"],
        },
        "certifications": [],
        "projects": [],
        "candidate_years": 0.0,
        "work_authorization": {
            "authorized_countries": ["India"],
            "requires_sponsorship_outside_authorized_countries": True,
        },
    }

    result = analyze_single_job(job, candidate_context)

    expected_fields = {
        "job",
        "job_analysis",
        "skill_gap",
        "job_fit",
        "location_eligibility",
        "decision_explanation",
        "application_strategy",
        "preparation_plan",
    }

    assert expected_fields.issubset(result.keys())
    assert "overall_score" in result["job_fit"]
    assert "status" in result["location_eligibility"]