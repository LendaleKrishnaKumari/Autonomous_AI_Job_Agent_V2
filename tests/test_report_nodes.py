
from agent.nodes import report_nodes


def test_generate_daily_report_contains_metrics():
    html = report_nodes.generate_daily_report({
        "run_id": 1,
        "run_status": "completed",
        "jobs_scraped": 100,
        "jobs_filtered": 20,
        "jobs_scored": 100,
        "applications_attempted": 5,
        "email_drafts": [],
        "emails_sent": 0,
        "hr_drip_results": [],
        "hr_drips_sent": 0,
        "errors": [],
        "warnings": [],
        "eligible_jobs": [
            {"job_fit": {"overall_score": 85}},
            {"job_fit": {"overall_score": 75}},
        ],
        "manual_review_jobs": [
            {"title": "Developer"}
        ],
        "ineligible_jobs": [
            {"title": "Senior Engineer"}
        ],
        "intelligence_analyzed": 4,
        "scored_jobs": [
            {"match_score": 90},
            {"match_score": 70},
        ],
    })

    assert "Daily Execution Report" in html
    assert "Jobs scraped" in html
    assert "Applications attempted" in html
    assert "Eligible jobs" in html
    assert "Manual-review jobs" in html
    assert "Ineligible jobs" in html
    assert "Intelligence analyses completed" in html
    assert "Average job-fit score" in html
    assert "80.00" in html
    assert "Average scored-job match score" in html
    assert "80.00" in html


def test_report_node_creates_html_and_stats(tmp_path, monkeypatch):
    monkeypatch.setattr(report_nodes, "REPORT_DIR", tmp_path)

    monkeypatch.setattr(
        report_nodes.db_manager,
        "init_db",
        lambda: None,
    )

    monkeypatch.setattr(
        report_nodes.db_manager,
        "fetch_one",
        lambda *args: None,
    )

    monkeypatch.setattr(
        report_nodes.db_manager,
        "fetch_all",
        lambda *args: [],
    )

    saved = {}

    def mock_upsert_daily_stats(**kwargs):
        saved["stats"] = kwargs

    monkeypatch.setattr(
        report_nodes.db_manager,
        "upsert_daily_stats",
        mock_upsert_daily_stats,
    )

    result = report_nodes.report_node({
        "run_id": 999,
        "run_status": "completed",
        "jobs_scraped": 10,
        "jobs_filtered": 5,
        "jobs_scored": 10,
        "applications_attempted": 2,
        "email_drafts": [],
        "emails_sent": 0,
        "hr_drip_results": [],
        "hr_drips_sent": 0,
        "errors": [],
        "warnings": [],
        "eligible_jobs": [
            {"job_fit": {"overall_score": 80}},
            {"job_fit": {"overall_score": 60}},
        ],
        "manual_review_jobs": [
            {"title": "Python Developer"}
        ],
        "ineligible_jobs": [
            {"title": "Senior Engineer"}
        ],
        "intelligence_analyzed": 4,
        "scored_jobs": [
            {"match_score": 90},
            {"match_score": 70},
        ],
    })

    assert result["report_path"]
    assert result["report_html"]

    metrics = result["run_summary"]["metrics"]

    assert metrics["jobs_scraped"] == 10
    assert metrics["eligible_jobs"] == 2
    assert metrics["manual_review_jobs"] == 1
    assert metrics["ineligible_jobs"] == 1
    assert metrics["intelligence_analyzed"] == 4
    assert metrics["average_job_fit_score"] == 70.0
    assert metrics["average_scored_job_match_score"] == 80.0

    assert tmp_path.exists()
    assert len(list(tmp_path.glob("*.html"))) == 1

    # Verify database persistence.
    assert "stats" in saved

    stats = saved["stats"]

    assert len(stats) == 15
    assert stats["jobs_scraped"] == 10
    assert stats["jobs_filtered"] == 5
    assert stats["jobs_scored"] == 10
    assert stats["applications_attempted"] == 2
    assert stats["emails_sent"] == 0
    assert stats["hr_drips_sent"] == 0
    assert stats["failures"] == 0
    assert stats["eligible_jobs"] == 2
    assert stats["manual_review_jobs"] == 1
    assert stats["ineligible_jobs"] == 1
    assert stats["intelligence_analyzed"] == 4
    assert stats["average_job_fit_score"] == 70.0


def test_generate_daily_report_includes_decision_explanations():
    html = report_nodes.generate_daily_report({
        "run_id": 1,
        "run_status": "completed",
        "eligible_jobs": [
            {
                "title": "Python Developer",
                "company": "Example Company",
                "job_fit": {"overall_score": 85},
                "intelligence": {
                    "decision_explanation": {
                        "status": "Eligible",
                        "summary": "Job is eligible based on available evidence.",
                        "evidence_found": [
                            "Employer confirms hiring in India."
                        ],
                        "missing_evidence": [],
                        "recommended_actions": [
                            "Proceed with application preparation."
                        ],
                    }
                },
            }
        ],
        "manual_review_jobs": [
            {
                "title": "AI Engineer",
                "company": "Test Company",
                "intelligence": {
                    "decision_explanation": {
                        "status": "Uncertain",
                        "summary": "Manual review is required.",
                        "evidence_found": [
                            "Job location was evaluated."
                        ],
                        "missing_evidence": [
                            "Visa sponsorship is not confirmed."
                        ],
                        "recommended_actions": [
                            "Contact employer to confirm sponsorship."
                        ],
                    }
                },
            }
        ],
        "ineligible_jobs": [
            {
                "title": "Senior Engineer",
                "company": "Another Company",
                "intelligence": {
                    "decision_explanation": {
                        "status": "Ineligible",
                        "summary": "Employment restriction identified.",
                        "evidence_found": [
                            "Employer excludes hiring in India."
                        ],
                        "missing_evidence": [],
                        "recommended_actions": [],
                    }
                },
            }
        ],
    })

    assert "Decision Explanations" in html
    assert "Python Developer" in html
    assert "AI Engineer" in html
    assert "Senior Engineer" in html
    assert "Visa sponsorship is not confirmed." in html
    assert "Contact employer to confirm sponsorship." in html


def test_generate_daily_report_handles_missing_explanations():
    html = report_nodes.generate_daily_report({
        "eligible_jobs": [
            {"title": "Python Developer"}
        ],
        "manual_review_jobs": [
            {"title": "AI Engineer"}
        ],
        "ineligible_jobs": [
            {"title": "Senior Engineer"}
        ],
    })

    assert "Daily Execution Report" in html
    assert "Decision Explanations" in html


def test_generate_daily_report_escapes_explanation_html():
    html = report_nodes.generate_daily_report({
        "manual_review_jobs": [
            {
                "title": "<script>alert('test')</script>",
                "company": "Test Company",
                "intelligence": {
                    "decision_explanation": {
                        "status": "Uncertain",
                        "summary": "<script>alert('unsafe')</script>",
                        "evidence_found": [],
                        "missing_evidence": [],
                        "recommended_actions": [],
                    }
                },
            }
        ],
    })

    assert "<script>alert('unsafe')</script>" not in html
    assert "&lt;script&gt;" in html


def test_build_application_lifecycle_summary(monkeypatch):
    def mock_fetch_all(query, parameters=()):
        if "GROUP BY status" in query:
            return [
                {"status": "dry_run", "total": 18},
                {"status": "prepared", "total": 2},
                {"status": "applied", "total": 3},
                {"status": "interview", "total": 1},
            ]

        if "GROUP BY new_status" in query:
            return [
                {"new_status": "applied", "total": 3},
                {"new_status": "interview", "total": 1},
            ]

        return []

    monkeypatch.setattr(
        report_nodes.db_manager,
        "fetch_all",
        mock_fetch_all,
    )

    result = report_nodes.build_application_lifecycle_summary()

    assert result["total_applications"] == 24
    assert result["dry_run_applications"] == 18
    assert result["submitted_applications"] == 4
    assert result["status_counts"]["prepared"] == 2
    assert result["status_counts"]["applied"] == 3
    assert result["status_counts"]["interview"] == 1
    assert result["total_status_transitions"] == 4


def test_application_lifecycle_defaults_to_empty():
    html = report_nodes.generate_daily_report({})

    assert "Application Lifecycle Summary" in html
    assert "Total application records" in html
    assert "Submitted applications" in html


def test_json_report_includes_application_lifecycle():
    lifecycle = {
        "total_applications": 18,
        "submitted_applications": 0,
        "dry_run_applications": 18,
        "status_counts": {
            "dry_run": 18,
            "prepared": 0,
        },
        "total_status_transitions": 0,
        "transitions_by_status": {},
    }

    result = report_nodes.build_decision_explanation_data({
        "application_lifecycle": lifecycle,
    })

    assert result["application_lifecycle"] == lifecycle




from datetime import datetime, timedelta


def test_build_seven_day_trend(monkeypatch):
    today = datetime.now().astimezone().date()
    two_days_ago = today - timedelta(days=2)

    mock_rows = [
        {
            "stat_date": two_days_ago.isoformat(),
            "jobs_scraped": 100,
            "applications_attempted": 2,
            "emails_sent": 1,
        },
        {
            "stat_date": today.isoformat(),
            "jobs_scraped": 417,
            "applications_attempted": 0,
            "emails_sent": 0,
        },
    ]

    monkeypatch.setattr(
        report_nodes.db_manager,
        "fetch_all",
        lambda *args: mock_rows,
    )

    trend = report_nodes.build_seven_day_trend()

    assert len(trend) == 7
    assert trend[-1]["date"] == today.isoformat()
    assert trend[-1]["jobs_scraped"] == 417
    assert trend[-1]["applications_attempted"] == 0

    assert trend[-3]["date"] == two_days_ago.isoformat()
    assert trend[-3]["jobs_scraped"] == 100

    assert trend[-2]["jobs_scraped"] == 0


def test_generate_trend_chart_section():
    trend = [
        {
            "date": "2026-11-25",
            "jobs_scraped": 100,
            "applications_attempted": 2,
            "emails_sent": 1,
        },
        {
            "date": "2026-11-26",
            "jobs_scraped": 416,
            "applications_attempted": 0,
            "emails_sent": 0,
        },
    ]

    html = report_nodes.generate_trend_chart_section(trend)

    assert "7-Day Activity Trends" in html
    assert "Jobs Scraped" in html
    assert "Applications Attempted" in html
    assert "Emails Sent" in html
    assert "Nov 25" in html
    assert "Nov 26" in html
    assert "416" in html


def test_generate_trend_chart_handles_empty_data():
    html = report_nodes.generate_trend_chart_section([])

    assert "7-Day Activity Trends" in html
    assert "No historical activity data available." in html


def test_report_distinguishes_attempted_from_successfully_applied():
    state = {
        "applications_attempted": 3,
        "application_results": [
            {
                "status": "dry_run",
                "submission_performed": False,
            },
            {
                "status": "applied",
                "submission_performed": True,
            },
            {
                "status": "applied",
                "submission_performed": False,
            },
        ],
    }

    html = report_nodes.generate_daily_report(state)

    assert "Applications attempted" in html
    assert "Applications successfully applied" in html
    assert "Applications successfully applied</td><td>1" in html
