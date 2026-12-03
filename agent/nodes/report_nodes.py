
import json
import logging
from datetime import datetime
from html import escape
from pathlib import Path

from database import db_manager
from datetime import datetime, timedelta


logger = logging.getLogger(__name__)

REPORT_DIR = Path("reports")

def build_application_lifecycle_summary(user_id=None):
    """Build application lifecycle metrics, optionally scoped to one user."""

    from intelligence.application_lifecycle import APPLICATION_STATUSES

    status_counts = {status: 0 for status in APPLICATION_STATUSES}
    status_counts.update({"dry_run": 0, "pending": 0})

    if user_id is None:
        rows = db_manager.fetch_all(
            """
            SELECT status, COUNT(*) AS total
            FROM applications
            GROUP BY status
            """
        )
        history_rows = db_manager.fetch_all(
            """
            SELECT new_status, COUNT(*) AS total
            FROM application_status_history
            GROUP BY new_status
            """
        )
    else:
        rows = db_manager.fetch_all(
            """
            SELECT status, COUNT(*) AS total
            FROM applications
            WHERE user_id = ?
            GROUP BY status
            """,
            (int(user_id),),
        )
        history_rows = db_manager.fetch_all(
            """
            SELECT h.new_status, COUNT(*) AS total
            FROM application_status_history h
            JOIN applications a ON a.id = h.application_id
            WHERE a.user_id = ?
            GROUP BY h.new_status
            """,
            (int(user_id),),
        )

    for row in rows:
        status = row["status"] or "unknown"
        status_counts[status] = row["total"]

    transitions_by_status = {
        row["new_status"]: row["total"] for row in history_rows
    }

    submitted_statuses = (
        "applied", "assessment", "interview", "offer", "rejected"
    )
    submitted_applications = sum(
        status_counts.get(status, 0) for status in submitted_statuses
    )

    return {
        "total_applications": sum(status_counts.values()),
        "submitted_applications": submitted_applications,
        "dry_run_applications": status_counts.get("dry_run", 0),
        "status_counts": status_counts,
        "total_status_transitions": sum(transitions_by_status.values()),
        "transitions_by_status": transitions_by_status,
    }


def build_seven_day_trend(user_id=None):
    """Build seven days of activity, scoped to a user when supplied."""

    end_date = datetime.now().astimezone().date()
    start_date = end_date - timedelta(days=6)

    if user_id is None:
        rows = db_manager.fetch_all(
            """
            SELECT stat_date,
                   SUM(jobs_scraped) AS jobs_scraped,
                   SUM(applications_attempted) AS applications_attempted,
                   SUM(emails_sent) AS emails_sent
            FROM daily_stats
            WHERE stat_date >= ? AND stat_date <= ?
            GROUP BY stat_date
            ORDER BY stat_date ASC
            """,
            (start_date.isoformat(), end_date.isoformat()),
        )
    else:
        rows = db_manager.fetch_all(
            """
            SELECT date(started_at) AS stat_date,
                   SUM(jobs_scraped) AS jobs_scraped,
                   SUM(applications_attempted) AS applications_attempted,
                   SUM(emails_sent) AS emails_sent
            FROM runs
            WHERE user_id = ?
              AND date(started_at) >= ?
              AND date(started_at) <= ?
            GROUP BY date(started_at)
            ORDER BY date(started_at) ASC
            """,
            (int(user_id), start_date.isoformat(), end_date.isoformat()),
        )

    recorded = {
        str(row["stat_date"]): {
            "jobs_scraped": int(row["jobs_scraped"] or 0),
            "applications_attempted": int(row["applications_attempted"] or 0),
            "emails_sent": int(row["emails_sent"] or 0),
        }
        for row in rows
    }

    return [
        {
            "date": (start_date + timedelta(days=offset)).isoformat(),
            **recorded.get(
                (start_date + timedelta(days=offset)).isoformat(),
                {
                    "jobs_scraped": 0,
                    "applications_attempted": 0,
                    "emails_sent": 0,
                },
            ),
        }
        for offset in range(7)
    ]


def calculate_duration(started_at, completed_at):
    """Calculate run duration from ISO-formatted timestamps."""

    if not started_at or not completed_at:
        return 0.0

    try:
        start = datetime.fromisoformat(started_at)
        end = datetime.fromisoformat(completed_at)
        return max(0.0, (end - start).total_seconds())
    except (TypeError, ValueError):
        return 0.0


def calculate_average_job_fit_score(eligible_jobs):
    """Calculate average job-fit score for eligible jobs."""

    fit_scores = []

    for job in eligible_jobs:
        if not isinstance(job, dict):
            continue

        job_fit = job.get("job_fit", {})
        if not isinstance(job_fit, dict):
            continue

        score = job_fit.get("overall_score")

        if isinstance(score, (int, float)) and not isinstance(score, bool):
            fit_scores.append(score)

    return sum(fit_scores) / len(fit_scores) if fit_scores else 0.0

def calculate_average_scored_job_match_score(scored_jobs):
    """Calculate average match score across all successfully scored jobs."""

    match_scores = []

    for job in scored_jobs:
        if not isinstance(job, dict):
            continue

        score = job.get("match_score")

        if isinstance(score, (int, float)) and not isinstance(score, bool):
            match_scores.append(score)

    return (
        sum(match_scores) / len(match_scores)
        if match_scores
        else 0.0
    )

def generate_decision_explanation_section(
    eligible_jobs,
    manual_review_jobs,
    ineligible_jobs,
):
    """Generate escaped HTML for individual job decision explanations."""

    sections = [
        ("Eligible Jobs", eligible_jobs),
        ("Jobs Requiring Manual Review", manual_review_jobs),
        ("Ineligible Jobs", ineligible_jobs),
    ]

    html_sections = []

    for section_title, jobs in sections:
        html_sections.append(f"<h3>{escape(section_title)}</h3>")

        if not jobs:
            html_sections.append("<p>No jobs in this category.</p>")
            continue

        for job in jobs:
            if not isinstance(job, dict):
                continue

            title = escape(str(job.get("title", "Untitled job")))
            company = escape(str(job.get("company", "Unknown company")))

            intelligence = job.get("intelligence", {})
            if not isinstance(intelligence, dict):
                intelligence = {}

            explanation = intelligence.get("decision_explanation", {})
            if not isinstance(explanation, dict):
                explanation = {}

            status = escape(
                str(
                    explanation.get(
                        "status",
                        job.get("eligibility_status", "Not available"),
                    )
                )
            )

            summary = escape(
                str(
                    explanation.get(
                        "summary",
                        "No decision explanation available.",
                    )
                )
            )

            html_sections.append(
                f"""
                <div class="job-explanation">
                    <h4>{title}</h4>
                    <p><strong>Company:</strong> {company}</p>
                    <p><strong>Status:</strong> {status}</p>
                    <p><strong>Summary:</strong> {summary}</p>
                """
            )

            list_fields = [
                ("Evidence Found", "evidence_found"),
                ("Missing Evidence", "missing_evidence"),
                ("Recommended Actions", "recommended_actions"),
            ]

            for label, field in list_fields:
                html_sections.append(
                    f"<p><strong>{escape(label)}:</strong></p>"
                )

                values = explanation.get(field, [])
                if not isinstance(values, list):
                    values = []

                if values:
                    html_sections.append("<ul>")
                    for value in values:
                        html_sections.append(
                            f"<li>{escape(str(value))}</li>"
                        )
                    html_sections.append("</ul>")
                else:
                    html_sections.append("<p>None recorded.</p>")

            html_sections.append("</div>")

    return "<h2>Decision Explanations</h2>" + "".join(html_sections)


def build_decision_explanation_data(state):
    """Build JSON-serializable decision explanation data."""

    categories = [
        ("eligible", "Eligible Jobs"),
        ("manual_review", "Jobs Requiring Manual Review"),
        ("ineligible", "Ineligible Jobs"),
    ]

    result = {
        "generated_at": datetime.now().astimezone().isoformat(),

        "run_metrics": {
            "jobs_scraped": state.get("jobs_scraped", 0),
            "jobs_filtered": state.get("jobs_filtered", 0),
            "jobs_analyzed": state.get("jobs_analyzed", 0),
            "jobs_scored": state.get("jobs_scored", 0),
            "eligible_jobs": len(state.get("eligible_jobs", [])),
            "manual_review_jobs": len(
                state.get("manual_review_jobs", [])
            ),
            "ineligible_jobs": len(state.get("ineligible_jobs", [])),
            "average_job_fit_score": calculate_average_job_fit_score(
                state.get("eligible_jobs", [])
            ),
            "average_scored_job_match_score": calculate_average_scored_job_match_score(
                state.get("scored_jobs", [])
            ),
            "intelligence_analyzed": state.get(
                "intelligence_analyzed", 0
            ),
            "applications_attempted": state.get(
                "applications_attempted", 0
            ),
            "applications_successfully_applied": sum(
                1
                for application in state.get("application_results", [])
                if (
                    isinstance(application, dict)
                    and application.get("status") == "applied"
                    and application.get("submission_performed") is True
                )
            ),
            "emails_sent": state.get("emails_sent", 0),
            "hr_drips_sent": state.get("hr_drips_sent", 0),
        },

        "categories": {},
        "application_lifecycle": state.get(
            "application_lifecycle",
            {},
        ),
    }

    for category_key, category_label in categories:
        jobs = state.get(
            {
                "eligible": "eligible_jobs",
                "manual_review": "manual_review_jobs",
                "ineligible": "ineligible_jobs",
            }[category_key],
            [],
        )

        category_jobs = []

        for job in jobs:
            if not isinstance(job, dict):
                continue

            intelligence = job.get("intelligence", {})
            if not isinstance(intelligence, dict):
                intelligence = {}

            explanation = intelligence.get("decision_explanation", {})
            if not isinstance(explanation, dict):
                explanation = {}

            job_fit = job.get("job_fit", {})
            if not isinstance(job_fit, dict):
                job_fit = {}

            category_jobs.append({
                "title": job.get("title", "Untitled job"),
                "company": job.get("company", "Unknown company"),
                "location": job.get("location", ""),
                "job_url": job.get("job_url", ""),
                "source": job.get("source", ""),
                "eligibility_status": job.get(
                    "eligibility_status",
                    "Not available",
                ),
                "job_fit_score": job_fit.get("overall_score"),
                "decision_explanation": {
                    "status": explanation.get(
                        "status",
                        job.get("eligibility_status", "Not available"),
                    ),
                    "summary": explanation.get(
                        "summary",
                        "No decision explanation available.",
                    ),
                    "evidence_found": explanation.get(
                        "evidence_found", []
                    ),
                    "missing_evidence": explanation.get(
                        "missing_evidence", []
                    ),
                    "recommended_actions": explanation.get(
                        "recommended_actions", []
                    ),
                },
                "intelligence_error": job.get("intelligence_error"),
            })

        result["categories"][category_key] = {
            "label": category_label,
            "count": len(category_jobs),
            "jobs": category_jobs,
        }

    return result



def generate_trend_chart_section(trend):
    """Render three compact seven-day activity charts."""

    if not trend:
        return """
        <h2>7-Day Activity Trends</h2>
        <p>No historical activity data available.</p>
        """

    chart_metrics = [
        ("jobs_scraped", "Jobs Scraped"),
        ("applications_attempted", "Applications Attempted"),
        ("emails_sent", "Emails Sent"),
    ]

    sections = ["<h2>7-Day Activity Trends</h2>"]

    for metric_key, metric_label in chart_metrics:
        values = [
            max(0, int(day.get(metric_key, 0) or 0))
            for day in trend
        ]
        maximum = max(values, default=0)

        sections.append(
            f'<div class="trend-chart"><h3>{escape(metric_label)}</h3>'
        )

        for day, value in zip(trend, values):
            bar_width = (value / maximum * 100) if maximum else 0

            try:
                date_label = datetime.strptime(
                    str(day["date"]), "%Y-%m-%d"
                ).strftime("%b %d")
            except (KeyError, TypeError, ValueError):
                date_label = "Unknown"

            sections.append(
                f"""
                <div class="trend-row">
                    <span class="trend-date">{escape(date_label)}</span>
                    <div class="trend-track">
                        <div class="trend-bar"
                             style="width: {bar_width:.2f}%"></div>
                    </div>
                    <span class="trend-value">{value}</span>
                </div>
                """
            )

        sections.append("</div>")

    return "".join(sections)



def generate_daily_report(state):
    """Generate a standalone HTML execution report."""

    eligible_jobs = state.get("eligible_jobs", [])
    manual_review_jobs = state.get("manual_review_jobs", [])
    ineligible_jobs = state.get("ineligible_jobs", [])

    average_fit_score = calculate_average_job_fit_score(eligible_jobs)

    scored_jobs = state.get("scored_jobs", [])

    average_scored_match_score = calculate_average_scored_job_match_score(
        scored_jobs
    )

    lifecycle = state.get("application_lifecycle", {})

    lifecycle_status_counts = lifecycle.get(
        "status_counts", {}
    )

    lifecycle_rows = "".join(
        f"<tr><td>{escape(str(status))}</td>"
        f"<td>{escape(str(count))}</td></tr>"
        for status, count in lifecycle_status_counts.items()
    )

    if not lifecycle_rows:
        lifecycle_rows = (
            "<tr><td colspan='2'>No application records available.</td></tr>"
        )

    metrics = {
        "Jobs scraped": state.get("jobs_scraped", 0),
        "Jobs filtered": state.get("jobs_filtered", 0),
        "Jobs analyzed": state.get("jobs_analyzed", 0),
        "Jobs scored": state.get("jobs_scored", 0),
        "Applications attempted": state.get("applications_attempted", 0),
        "Applications successfully applied": sum(
            1
            for application in state.get("application_results", [])
            if (
                isinstance(application, dict)
                and application.get("status") == "applied"
                and application.get("submission_performed") is True
            )
        ),
        "Application email drafts": len(state.get("email_drafts", [])),
        "Emails sent": state.get("emails_sent", 0),
        "HR follow-up drafts": len(state.get("hr_drip_results", [])),
        "HR drips sent": state.get("hr_drips_sent", 0),
        "Eligible jobs": len(eligible_jobs),
        "Manual-review jobs": len(manual_review_jobs),
        "Ineligible jobs": len(ineligible_jobs),
        "Intelligence analyses completed": state.get(
            "intelligence_analyzed", 0
        ),
        "Average job-fit score": f"{average_fit_score:.2f}",
        "Average scored-job match score": f"{average_scored_match_score:.2f}",
        "Failures": len(state.get("errors", [])),
    }

    metric_rows = "".join(
        f"<tr><td>{escape(str(name))}</td>"
        f"<td>{escape(str(value))}</td></tr>"
        for name, value in metrics.items()
    )

    error_items = "".join(
        f"<li>{escape(str(error))}</li>"
        for error in state.get("errors", [])
    ) or "<li>No errors recorded.</li>"

    warning_items = "".join(
        f"<li>{escape(str(warning))}</li>"
        for warning in state.get("warnings", [])
    ) or "<li>No warnings recorded.</li>"

    decision_explanations_html = generate_decision_explanation_section(
        eligible_jobs,
        manual_review_jobs,
        ineligible_jobs,
    )

    trend_html = generate_trend_chart_section(
        state.get("seven_day_trend", [])
    )

    duration = calculate_duration(
        state.get("started_at"),
        state.get("completed_at"),
    )

    generated_at = datetime.now().astimezone().isoformat()

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Daily Job Agent Report</title>
<style>
body {{
    font-family: Arial, sans-serif;
    margin: 35px;
    color: #222;
}}
h1, h2 {{ color: #183153; }}
table {{
    border-collapse: collapse;
    width: 100%;
    max-width: 750px;
}}
th, td {{
    border: 1px solid #ccc;
    padding: 10px;
    text-align: left;
}}
th {{ background: #edf2f7; }}
.job-explanation {{
    border: 1px solid #ccc;
    border-radius: 6px;
    padding: 15px;
    margin: 15px 0;
    max-width: 900px;
}}
.job-explanation h4 {{ color: #183153; }}
.trend-chart {{
    max-width: 750px;
    margin: 20px 0;
    padding: 15px;
    border: 1px solid #ddd;
    border-radius: 6px;
}}

.trend-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 10px 0;
}}

.trend-date {{
    width: 55px;
    font-size: 12px;
}}

.trend-track {{
    flex: 1;
    height: 14px;
    background: #edf2f7;
    border-radius: 4px;
    overflow: hidden;
}}

.trend-bar {{
    height: 100%;
    background: #3182ce;
    border-radius: 4px;
}}

.trend-value {{
    width: 45px;
    text-align: right;
    font-size: 12px;
}}
</style>
</head>
<body>
<h1>Autonomous AI Job Application Agent</h1>
<h2>Daily Execution Report</h2>
<p>Generated: {escape(generated_at)}</p>
<p>Run ID: {escape(str(state.get("run_id", "N/A")))}</p>
<p>Run status: {escape(str(state.get("run_status", "unknown")))}</p>
<p>Duration: {duration:.2f} seconds</p>

<h2>Execution Metrics</h2>
<table>
<tr><th>Metric</th><th>Value</th></tr>
{metric_rows}
</table>

{trend_html}

<h2>Application Lifecycle Summary</h2>

<table>
<tr><th>Metric</th><th>Value</th></tr>
<tr>
    <td>Total application records</td>
    <td>{escape(str(lifecycle.get("total_applications", 0)))}</td>
</tr>
<tr>
    <td>Submitted applications</td>
    <td>{escape(str(lifecycle.get("submitted_applications", 0)))}</td>
</tr>
<tr>
    <td>Dry-run applications</td>
    <td>{escape(str(lifecycle.get("dry_run_applications", 0)))}</td>
</tr>
<tr>
    <td>Total status transitions</td>
    <td>{escape(str(lifecycle.get("total_status_transitions", 0)))}</td>
</tr>
</table>

<h3>Application Counts by Status</h3>
<table>
<tr><th>Status</th><th>Count</th></tr>
{lifecycle_rows}
</table>

{decision_explanations_html}

<h2>Errors</h2>
<ul>{error_items}</ul>

<h2>Warnings</h2>
<ul>{warning_items}</ul>
</body>
</html>
"""


def report_node(state: dict) -> dict:
    """Generate reports and persist daily statistics."""

    errors = list(state.get("errors", []))

    try:
        db_manager.init_db()

        completed_at = state.get("completed_at")
        if not completed_at:
            completed_at = datetime.now().astimezone().isoformat()

        user_id = state.get("user_id")
        application_lifecycle = build_application_lifecycle_summary(user_id)
        seven_day_trend = build_seven_day_trend(user_id)

        report_state = {
            **state,
            "completed_at": completed_at,
            "application_lifecycle": application_lifecycle,
            "seven_day_trend": seven_day_trend,
        }

        report_html = generate_daily_report(report_state)

        report_date = datetime.now().astimezone().date()
        date_string = report_date.isoformat()

        if user_id is not None:
            report_directory = REPORT_DIR / "users" / str(int(user_id))
        else:
            report_directory = REPORT_DIR

        report_directory.mkdir(parents=True, exist_ok=True)

        run_suffix = f"_run_{state.get('run_id')}" if state.get("run_id") is not None else ""
        report_path = report_directory / f"daily_report_{date_string}{run_suffix}.html"
        report_path.write_text(report_html, encoding="utf-8")

        # Save structured decision explanations for dashboard access.
        explanation_data = build_decision_explanation_data(report_state)

        explanation_path = report_directory / (
            f"daily_report_{date_string}{run_suffix}.json"
        )
        explanation_path.write_text(
            json.dumps(
                explanation_data,
                ensure_ascii=False,
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )

        duration = calculate_duration(
            state.get("started_at"),
            completed_at,
        )

        eligible_jobs = state.get("eligible_jobs", [])
        manual_review_jobs = state.get("manual_review_jobs", [])
        ineligible_jobs = state.get("ineligible_jobs", [])

        average_job_fit_score = calculate_average_job_fit_score(
            eligible_jobs
        )

        run_id = state.get("run_id")

        if run_id is not None:
            if user_id is None:
                existing_run = db_manager.fetch_one(
                    "SELECT id FROM runs WHERE id = ? AND user_id IS NULL",
                    (run_id,),
                )
                # Preserve legacy behavior when a historical/system run
                # cannot be found.
                if not existing_run:
                    run_id = None
            else:
                existing_run = db_manager.fetch_one(
                    "SELECT id FROM runs WHERE id = ? AND user_id = ?",
                    (run_id, int(user_id)),
                )
                if not existing_run:
                    raise ValueError(
                        "Report run does not belong to the supplied user."
                    )

        if user_id is None:
            db_manager.upsert_daily_stats(
                stat_date=date_string,
                run_id=run_id,
                jobs_scraped=state.get("jobs_scraped", 0),
                jobs_filtered=state.get("jobs_filtered", 0),
                jobs_scored=state.get("jobs_scored", 0),
                applications_attempted=state.get("applications_attempted", 0),
                emails_sent=state.get("emails_sent", 0),
                hr_drips_sent=state.get("hr_drips_sent", 0),
                failures=len(errors),
                duration_seconds=duration,
                eligible_jobs=len(eligible_jobs),
                manual_review_jobs=len(manual_review_jobs),
                ineligible_jobs=len(ineligible_jobs),
                intelligence_analyzed=state.get("intelligence_analyzed", 0),
                average_job_fit_score=average_job_fit_score,
            )


        summary = {
            "report_date": date_string,
            "report_path": str(report_path),
            "explanation_path": str(explanation_path),
            "duration_seconds": duration,
            "metrics": {
                "jobs_scraped": state.get("jobs_scraped", 0),
                "jobs_filtered": state.get("jobs_filtered", 0),
                "jobs_analyzed": state.get("jobs_analyzed", 0),
                "jobs_scored": state.get("jobs_scored", 0),
                "eligible_jobs": len(eligible_jobs),
                "manual_review_jobs": len(manual_review_jobs),
                "ineligible_jobs": len(ineligible_jobs),
                "intelligence_analyzed": state.get(
                    "intelligence_analyzed", 0
                ),
                "average_job_fit_score": average_job_fit_score,
                "average_scored_job_match_score": calculate_average_scored_job_match_score(
                    state.get("scored_jobs", [])
                ),
                "applications_attempted": state.get(
                    "applications_attempted", 0
                ),
                "emails_sent": state.get("emails_sent", 0),
                "hr_drips_sent": state.get("hr_drips_sent", 0),
                "failures": len(errors),
            },
        }

        logger.info("Daily report generated: %s", report_path)
        logger.info("Decision explanation data generated: %s", explanation_path)

        return {
            "report_html": report_html,
            "report_path": str(report_path),
            "explanation_path": str(explanation_path),
            "completed_at": completed_at,
            "run_summary": summary,
            "application_lifecycle": application_lifecycle,
            "seven_day_trend": seven_day_trend,
            "errors": errors,
        }

    except Exception as error:
        logger.exception("Daily report generation failed")
        errors.append(f"Daily report generation failed: {error}")

        return {
            "errors": errors,
        }
