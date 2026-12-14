"""
Job Filtering Configuration
Rules for determining which jobs qualify for further processing.
"""

MINIMUM_MATCH_SCORE = 40

ALLOWED_EXPERIENCE_LEVELS = [
    "entry-level",
    "fresher",
    "junior",
    "graduate",
    "intern",
]

REMOVE_DUPLICATES = True
REJECT_EMPTY_JOBS = True

# Optional configurable exclusions. Keep empty until the user
# chooses specific companies, keywords, or role types to exclude.
BLACKLIST_KEYWORDS = []

# Additional job-title keywords accepted as relevant roles.
# These never override seniority or experience exclusions.
WHITELIST_TITLE_KEYWORDS = []
