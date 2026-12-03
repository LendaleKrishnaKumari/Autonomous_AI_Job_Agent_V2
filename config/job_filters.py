"""
Job Filtering Configuration
Rules for determining which jobs qualify for further processing.
"""

# Minimum acceptable job match score
MINIMUM_MATCH_SCORE = 40

# Experience categories we want to accept
ALLOWED_EXPERIENCE_LEVELS = [
    "entry-level",
    "fresher",
    "junior",
    "graduate",
    "intern",
]

# Enable or disable duplicate job filtering
REMOVE_DUPLICATES = True

# Reject jobs with missing titles or descriptions
REJECT_EMPTY_JOBS = True
