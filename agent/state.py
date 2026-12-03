
"""
Shared AgentState for the Autonomous AI Job Application Agent.
"""

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    # Run information
    run_id: int
    run_status: str
    started_at: str
    completed_at: str
    dry_run: bool
    # Owner for personal records created by this workflow (admin for scheduled runs).
    user_id: int
    candidate_context: dict[str, Any]

    # Memory
    memory: dict[str, Any]
    memory_summary: str

    # Job processing
    raw_jobs: list[dict[str, Any]]
    pre_filtered_jobs: list[dict[str, Any]]
    filtered_jobs: list[dict[str, Any]]
    scored_jobs: list[dict[str, Any]]
    eligible_jobs: list[dict[str, Any]]
    manual_review_jobs: list[dict[str, Any]]
    ineligible_jobs: list[dict[str, Any]]
    intelligence_analyzed: int

    # Applications
    applications: list[dict[str, Any]]
    application_results: list[dict[str, Any]]
    applications_attempted: int

    # Application emails
    email_drafts: list[dict[str, Any]]
    sent_emails: list[dict[str, Any]]
    emails_sent: int

    # HR outreach
    contacts: list[dict[str, Any]]
    hr_drip_results: list[dict[str, Any]]
    hr_drips_sent: int

    # Execution counts
    jobs_scraped: int
    jobs_pre_filtered: int
    jobs_filtered: int
    jobs_analyzed: int
    jobs_scored: int

    # Reporting
    report_html: str
    report_path: str
    explanation_path: str
    run_summary: dict[str, Any]
    application_lifecycle: dict[str, Any]
    seven_day_trend: list[dict[str, Any]]

    # Errors and warnings
    errors: list[str]
    warnings: list[str]
