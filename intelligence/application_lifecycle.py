
"""
Application Lifecycle Management

Defines standardized application statuses and validates
transitions between application lifecycle stages.
"""

# ==========================================================
# APPLICATION LIFECYCLE STATUSES
# ==========================================================

STATUS_PREPARED = "prepared"
STATUS_APPLIED = "applied"
STATUS_ASSESSMENT = "assessment"
STATUS_INTERVIEW = "interview"
STATUS_OFFER = "offer"
STATUS_REJECTED = "rejected"
STATUS_WITHDRAWN = "withdrawn"


APPLICATION_STATUSES = (
    STATUS_PREPARED,
    STATUS_APPLIED,
    STATUS_ASSESSMENT,
    STATUS_INTERVIEW,
    STATUS_OFFER,
    STATUS_REJECTED,
    STATUS_WITHDRAWN,
)


# ==========================================================
# TERMINAL STATUSES
# ==========================================================

TERMINAL_STATUSES = (
    STATUS_OFFER,
    STATUS_REJECTED,
    STATUS_WITHDRAWN,
)


# ==========================================================
# ALLOWED STATUS TRANSITIONS
# ==========================================================

ALLOWED_TRANSITIONS = {
    STATUS_PREPARED: {
        STATUS_APPLIED,
        STATUS_WITHDRAWN,
    },
    STATUS_APPLIED: {
        STATUS_ASSESSMENT,
        STATUS_INTERVIEW,
        STATUS_OFFER,
        STATUS_REJECTED,
        STATUS_WITHDRAWN,
    },
    STATUS_ASSESSMENT: {
        STATUS_INTERVIEW,
        STATUS_OFFER,
        STATUS_REJECTED,
        STATUS_WITHDRAWN,
    },
    STATUS_INTERVIEW: {
        STATUS_OFFER,
        STATUS_REJECTED,
        STATUS_WITHDRAWN,
    },
    STATUS_OFFER: set(),
    STATUS_REJECTED: set(),
    STATUS_WITHDRAWN: set(),
}


# ==========================================================
# TRANSITION VALIDATION
# ==========================================================

def is_valid_transition(current_status, new_status):
    """
    Check whether an application status transition is valid.

    Returns:
        bool: True when the transition is allowed.
    """

    if current_status not in APPLICATION_STATUSES:
        return False

    if new_status not in APPLICATION_STATUSES:
        return False

    return new_status in ALLOWED_TRANSITIONS[current_status]
