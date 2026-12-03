def normalize_skill_name(skill: str) -> str:
    """
    Normalize a skill name for comparison.

    Removes leading/trailing whitespace and converts
    the skill name to lowercase.
    """

    if not isinstance(skill, str):
        return ""

    return skill.strip().lower()

def compare_skills(
    job_skills: list[str],
    candidate_skills: list[str],
) -> dict[str, list[str]]:
    """
    Compare job-required skills against candidate skills.

    Returns matched and missing skills while preserving
    the original skill names and order from the job list.
    """

    candidate_skill_set = {
        normalize_skill_name(skill)
        for skill in candidate_skills
        if normalize_skill_name(skill)
    }

    matched_skills = []
    missing_skills = []

    for skill in job_skills:
        normalized_skill = normalize_skill_name(skill)

        if not normalized_skill:
            continue

        if normalized_skill in candidate_skill_set:
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    return {
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
    }


def calculate_skill_match_percentage(
    job_skills: list[str],
    candidate_skills: list[str],
) -> float:
    """
    Calculate the percentage of job skills matched by the candidate.

    Returns a percentage between 0 and 100.
    """

    comparison = compare_skills(job_skills, candidate_skills)

    total_skills = (
        len(comparison["matched_skills"])
        + len(comparison["missing_skills"])
    )

    if total_skills == 0:
        return 0.0

    matched_count = len(comparison["matched_skills"])

    percentage = (matched_count / total_skills) * 100

    return round(percentage, 2)


def analyze_skill_categories(
    job_skills: dict[str, list[str]],
    candidate_skills: dict[str, list[str]],
) -> dict[str, dict]:
    """
    Compare job and candidate skills category by category.

    Returns matched skills, missing skills, and match percentage
    for each skill category.
    """

    category_analysis = {}

    all_categories = list(job_skills.keys())

    for category in all_categories:
        category_job_skills = job_skills.get(category, [])
        category_candidate_skills = candidate_skills.get(category, [])

        comparison = compare_skills(
            category_job_skills,
            category_candidate_skills,
        )

        match_percentage = calculate_skill_match_percentage(
            category_job_skills,
            category_candidate_skills,
        )

        category_analysis[category] = {
            "matched_skills": comparison["matched_skills"],
            "missing_skills": comparison["missing_skills"],
            "match_percentage": match_percentage,
        }

    return category_analysis


def generate_skill_gap_summary(
    job_skills: dict[str, list[str]],
    candidate_skills: dict[str, list[str]],
) -> dict:
    """
    Generate an overall skill gap summary with category-wise analysis.
    """

    category_analysis = analyze_skill_categories(
        job_skills,
        candidate_skills,
    )

    all_job_skills = []

    for skills in job_skills.values():
        if isinstance(skills, list):
            all_job_skills.extend(skills)

    all_candidate_skills = []

    for skills in candidate_skills.values():
        if isinstance(skills, list):
            all_candidate_skills.extend(skills)

    overall_comparison = compare_skills(
        all_job_skills,
        all_candidate_skills,
    )

    overall_match_percentage = calculate_skill_match_percentage(
        all_job_skills,
        all_candidate_skills,
    )

    return {
        "total_job_skills": len(
            overall_comparison["matched_skills"]
            + overall_comparison["missing_skills"]
        ),
        "matched_skills": overall_comparison["matched_skills"],
        "missing_skills": overall_comparison["missing_skills"],
        "total_matched_skills": len(
            overall_comparison["matched_skills"]
        ),
        "total_missing_skills": len(
            overall_comparison["missing_skills"]
        ),
        "overall_match_percentage": overall_match_percentage,
        "category_analysis": category_analysis,
    }
