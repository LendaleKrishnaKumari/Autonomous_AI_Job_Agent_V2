from intelligence.skill_gap_analyzer import (
    normalize_skill_name,
    compare_skills,
    calculate_skill_match_percentage,
    analyze_skill_categories,
    generate_skill_gap_summary,
)


def test_normalize_skill_name_lowercase():
    assert normalize_skill_name("Python") == "python"


def test_normalize_skill_name_trims_whitespace():
    assert normalize_skill_name("  Machine Learning  ") == "machine learning"


def test_normalize_skill_name_preserves_symbols():
    assert normalize_skill_name("C++") == "c++"


def test_normalize_skill_name_empty_string():
    assert normalize_skill_name("") == ""


def test_normalize_skill_name_invalid_input():
    assert normalize_skill_name(None) == ""



def test_compare_skills_identifies_matches_and_missing():
    job_skills = ["Python", "SQL", "Docker", "Machine Learning"]
    candidate_skills = ["Python", "Machine Learning"]

    result = compare_skills(job_skills, candidate_skills)

    assert result["matched_skills"] == ["Python", "Machine Learning"]
    assert result["missing_skills"] == ["SQL", "Docker"]


def test_compare_skills_case_insensitive():
    job_skills = ["Python", "SQL"]
    candidate_skills = ["python", "sql"]

    result = compare_skills(job_skills, candidate_skills)

    assert result["matched_skills"] == ["Python", "SQL"]
    assert result["missing_skills"] == []


def test_compare_skills_preserves_job_skill_order():
    job_skills = ["Docker", "Python", "SQL"]
    candidate_skills = ["SQL", "Docker", "Python"]

    result = compare_skills(job_skills, candidate_skills)

    assert result["matched_skills"] == ["Docker", "Python", "SQL"]


def test_compare_skills_ignores_empty_job_skills():
    job_skills = ["Python", "", "  ", "SQL"]
    candidate_skills = ["Python"]

    result = compare_skills(job_skills, candidate_skills)

    assert result["matched_skills"] == ["Python"]
    assert result["missing_skills"] == ["SQL"]


def test_compare_skills_all_missing():
    job_skills = ["Python", "SQL"]
    candidate_skills = []

    result = compare_skills(job_skills, candidate_skills)

    assert result["matched_skills"] == []
    assert result["missing_skills"] == ["Python", "SQL"]


def test_compare_skills_empty_job_skills():
    result = compare_skills([], ["Python", "SQL"])

    assert result["matched_skills"] == []
    assert result["missing_skills"] == []


def test_skill_match_percentage_partial_match():
    job_skills = ["Python", "SQL", "Docker", "Machine Learning", "NLP"]
    candidate_skills = ["Python", "Machine Learning", "NLP"]

    result = calculate_skill_match_percentage(
        job_skills, candidate_skills
    )

    assert result == 60.0


def test_skill_match_percentage_full_match():
    job_skills = ["Python", "SQL", "Docker"]
    candidate_skills = ["Python", "SQL", "Docker", "Git"]

    result = calculate_skill_match_percentage(
        job_skills, candidate_skills
    )

    assert result == 100.0


def test_skill_match_percentage_no_match():
    job_skills = ["Python", "SQL"]
    candidate_skills = ["C++", "Java"]

    result = calculate_skill_match_percentage(
        job_skills, candidate_skills
    )

    assert result == 0.0


def test_skill_match_percentage_empty_job_skills():
    result = calculate_skill_match_percentage([], ["Python", "SQL"])

    assert result == 0.0


def test_skill_match_percentage_rounds_to_two_decimals():
    job_skills = ["Python", "SQL", "Docker"]
    candidate_skills = ["Python", "SQL"]

    result = calculate_skill_match_percentage(
        job_skills, candidate_skills
    )

    assert result == 66.67


def test_analyze_skill_categories_all_matched():
    job_skills = {
        "programming": ["Python", "C++"],
        "ai_ml": ["Machine Learning"],
    }

    candidate_skills = {
        "programming": ["Python", "C++"],
        "ai_ml": ["Machine Learning"],
    }

    result = analyze_skill_categories(job_skills, candidate_skills)

    assert result["programming"]["matched_skills"] == ["Python", "C++"]
    assert result["programming"]["missing_skills"] == []
    assert result["programming"]["match_percentage"] == 100.0

    assert result["ai_ml"]["matched_skills"] == ["Machine Learning"]
    assert result["ai_ml"]["missing_skills"] == []
    assert result["ai_ml"]["match_percentage"] == 100.0


def test_analyze_skill_categories_partial_match():
    job_skills = {
        "programming": ["Python", "C++", "Java"],
    }

    candidate_skills = {
        "programming": ["Python", "C++"],
    }

    result = analyze_skill_categories(job_skills, candidate_skills)

    assert result["programming"]["matched_skills"] == ["Python", "C++"]
    assert result["programming"]["missing_skills"] == ["Java"]
    assert result["programming"]["match_percentage"] == 66.67


def test_analyze_skill_categories_no_candidate_category():
    job_skills = {
        "embedded_systems": ["STM32", "UART"],
    }

    candidate_skills = {}

    result = analyze_skill_categories(job_skills, candidate_skills)

    assert result["embedded_systems"]["matched_skills"] == []
    assert result["embedded_systems"]["missing_skills"] == ["STM32", "UART"]
    assert result["embedded_systems"]["match_percentage"] == 0.0


def test_analyze_skill_categories_empty_job_category():
    job_skills = {
        "programming": [],
    }

    candidate_skills = {
        "programming": ["Python"],
    }

    result = analyze_skill_categories(job_skills, candidate_skills)

    assert result["programming"]["matched_skills"] == []
    assert result["programming"]["missing_skills"] == []
    assert result["programming"]["match_percentage"] == 0.0


def test_analyze_skill_categories_preserves_category_order():
    job_skills = {
        "programming": ["Python"],
        "ai_ml": ["Machine Learning"],
        "embedded_systems": ["STM32"],
    }

    candidate_skills = {}

    result = analyze_skill_categories(job_skills, candidate_skills)

    assert list(result.keys()) == [
        "programming",
        "ai_ml",
        "embedded_systems",
    ]


def test_generate_skill_gap_summary_full_match():
    job_skills = {
        "programming": ["Python", "C++"],
        "ai_ml": ["Machine Learning"],
    }

    candidate_skills = {
        "programming": ["Python", "C++"],
        "ai_ml": ["Machine Learning"],
    }

    result = generate_skill_gap_summary(job_skills, candidate_skills)

    assert result["total_job_skills"] == 3
    assert result["total_matched_skills"] == 3
    assert result["total_missing_skills"] == 0
    assert result["overall_match_percentage"] == 100.0
    assert result["missing_skills"] == []


def test_generate_skill_gap_summary_partial_match():
    job_skills = {
        "programming": ["Python", "C++", "Java"],
    }

    candidate_skills = {
        "programming": ["Python", "C++"],
    }

    result = generate_skill_gap_summary(job_skills, candidate_skills)

    assert result["total_job_skills"] == 3
    assert result["total_matched_skills"] == 2
    assert result["total_missing_skills"] == 1
    assert result["overall_match_percentage"] == 66.67
    assert result["missing_skills"] == ["Java"]


def test_generate_skill_gap_summary_no_match():
    job_skills = {
        "embedded_systems": ["STM32", "UART"],
    }

    candidate_skills = {
        "programming": ["Python"],
    }

    result = generate_skill_gap_summary(job_skills, candidate_skills)

    assert result["total_job_skills"] == 2
    assert result["total_matched_skills"] == 0
    assert result["total_missing_skills"] == 2
    assert result["overall_match_percentage"] == 0.0
    assert result["missing_skills"] == ["STM32", "UART"]


def test_generate_skill_gap_summary_empty_job_skills():
    job_skills = {}

    candidate_skills = {
        "programming": ["Python"],
    }

    result = generate_skill_gap_summary(job_skills, candidate_skills)

    assert result["total_job_skills"] == 0
    assert result["total_matched_skills"] == 0
    assert result["total_missing_skills"] == 0
    assert result["overall_match_percentage"] == 0.0


def test_generate_skill_gap_summary_includes_category_analysis():
    job_skills = {
        "programming": ["Python", "Java"],
        "ai_ml": ["Machine Learning"],
    }

    candidate_skills = {
        "programming": ["Python"],
        "ai_ml": ["Machine Learning"],
    }

    result = generate_skill_gap_summary(job_skills, candidate_skills)

    assert "category_analysis" in result

    assert result["category_analysis"]["programming"]["matched_skills"] == [
        "Python"
    ]

    assert result["category_analysis"]["programming"]["missing_skills"] == [
        "Java"
    ]

    assert result["category_analysis"]["ai_ml"]["match_percentage"] == 100.0
