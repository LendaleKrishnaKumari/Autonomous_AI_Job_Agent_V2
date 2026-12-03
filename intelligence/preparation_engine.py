# Preparation recommendation categories

PREPARATION_SKILLS = "Skills to Improve"
PREPARATION_TECHNICAL = "Technical Topics to Revise"
PREPARATION_PROJECTS = "Projects to Highlight"
PREPARATION_RESUME = "Resume Improvements"
PREPARATION_INTERVIEW = "Interview Preparation"
PREPARATION_PRIORITY = "Preparation Priority"


def generate_skill_preparation(missing_skills):
    """Generate preparation recommendations for missing skills."""

    if not missing_skills:
        return [
            "Your skills align well with the job requirements.",
            "Revise your existing technical skills before the interview.",
        ]

    recommendations = []

    for skill in missing_skills:
        recommendations.append(f"Learn or revise {skill}")

    return recommendations



def generate_technical_topics(missing_skills):
    """Generate technical topics to revise based on missing skills."""

    technical_topics = {
        "python": [
            "Python fundamentals",
            "Data structures",
            "Functions and OOP",
        ],
        "machine learning": [
            "Supervised and unsupervised learning",
            "Model evaluation metrics",
           "Overfitting and underfitting",
        ],
        "sql": [
            "SQL queries",
            "Joins and aggregations",
            "Database fundamentals",
        ],
        "embedded systems": [
            "Microcontrollers",
            "Interrupts",
            "Embedded C",
        ],
        "verilog": [
            "Combinational and sequential logic",
            "Finite State Machines",
            "RTL design",
        ],
    }

    topics = []

    for skill in missing_skills:
        normalized_skill = skill.lower().strip()

        if normalized_skill in technical_topics:
            topics.extend(technical_topics[normalized_skill])

        else:
            topics.append(f"Review fundamentals of {skill}")

    return list(dict.fromkeys(topics))


def generate_project_recommendations(projects):
    """Generate recommendations for highlighting relevant projects."""

    if not projects:
        return [
            "Review your project portfolio",
            "Prepare at least one project explanation",
        ]

    recommendations = []

    for project in projects:
        recommendations.append(
            f"Highlight {project} when discussing relevant experience"
        )

    return recommendations


def generate_resume_recommendations(missing_skills):
    """
    Generate resume improvement recommendations based on missing skills.
    """

    if not missing_skills:
        return [
            "Tailor your resume to emphasize the job's most relevant requirements",
            "Quantify project achievements wherever possible",
            "Highlight relevant technical experience",
        ]

    recommendations = [
        "Customize your resume summary for the target role",
        "Highlight projects relevant to the job requirements",
        "Emphasize skills that match the job description",
    ]

    for skill in missing_skills:
        recommendations.append(
            f"Add relevant experience or projects demonstrating {skill} if applicable"
        )

    return recommendations


def generate_interview_recommendations(missing_skills):
    """
    Generate interview preparation recommendations based on skill gaps.
    """

    recommendations = [
        "Prepare a clear self-introduction tailored to the role",
        "Practice explaining your technical projects",
        "Prepare examples demonstrating problem-solving abilities",
        "Review common technical interview questions",
        "Prepare behavioral interview answers using the STAR method",
    ]

    for skill in missing_skills:
        recommendations.append(
            f"Prepare to answer interview questions related to {skill}"
        )

    return recommendations


def determine_preparation_priority(missing_skills):
    """
    Determine preparation priority based on the number of missing skills.
    """

    missing_count = len(missing_skills)

    if missing_count == 0:
        return "Low"

    elif missing_count <= 2:
        return "Medium"

    elif missing_count <= 5:
        return "High"

    else:
        return "Very High"



def generate_preparation_plan(missing_skills, projects):
    """
    Generate a complete preparation plan by combining all preparation components.
    """

    return {
        PREPARATION_SKILLS: generate_skill_preparation(missing_skills),
        PREPARATION_TECHNICAL: generate_technical_topics(missing_skills),
        PREPARATION_PROJECTS: generate_project_recommendations(projects),
        PREPARATION_RESUME: generate_resume_recommendations(missing_skills),
        PREPARATION_INTERVIEW: generate_interview_recommendations(missing_skills),
        PREPARATION_PRIORITY: determine_preparation_priority(missing_skills),
    }
