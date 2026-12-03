
"""
Candidate preferences for the Autonomous AI Job Application Agent.
"""

# Job roles we want to target
TARGET_ROLES = [
    "AI Engineer",
    "Machine Learning Engineer",
    "Python Developer",
    "Software Engineer",
    "Data Scientist",
]

# Technical skills used for job matching
SKILLS = [
    "Python",
    "Machine Learning",
    "Artificial Intelligence",
    "SQL",
    "NLP",
    "LangChain",
    "Git",
    "REST API",
]

# Candidate experience level
EXPERIENCE_LEVEL = "Entry-level"

# Preferred work arrangement
PREFERRED_WORK_MODE = "remote"

# Preferred locations
PREFERRED_LOCATIONS = [
    "India",
    "Remote",
]

# Minimum salary preference (None means no salary filter)
MINIMUM_SALARY = None


# Job scoring weights (maximum total score = 100)
SCORING_WEIGHTS = {
    "skills": 40,
    "title": 25,
    "experience": 15,
    "remote": 10,
    "location": 10,
}
