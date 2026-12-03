# Dashboard workspace update

## What changed
- Reworked the existing Flask dashboard visual system into a responsive dark workspace while retaining the existing Jinja data sections and role-aware navigation.
- Reorganized navigation into Overview, Job Explorer, Applications, Email Workspace, Analytics and Agent Activity. Logs and Reports remain administrator-only.
- Added keyword, source-portal and application-status filters to Job Explorer.
- Added Analytics using existing `daily_stats` records.
- Added Agent Activity using existing shared `runs` records. Detailed log messages remain administrator-only.
- Added email draft previews and recipient display using existing stored email fields.
- Kept the application lifecycle page read-only. The project does not automatically submit applications.
- Kept email delivery behavior controlled by existing safety configuration; this UI change does not send email.
- Added dashboard regression tests for job filters, analytics and agent activity.
- Updated README feature and test-history sections.

## Validation performed on the uploaded source
- `dashboard/app.py` compiles successfully.
- `dashboard/templates/dashboard.html`, `login.html` and `register.html` pass Jinja template parsing.
- The full pytest suite could not be executed in the review container because Flask and the Flask extensions are not installed there. Run the dashboard tests and then the full suite in the project's `.venv`.

## Local validation commands
```powershell
python -m pytest -q tests/test_dashboard.py
python -m pytest -q
```

## Important
This archive contains source and templates only. It does not contain the production SQLite database, `.env`, logs, reports, or local virtual environment. It does retain the candidate folder from the uploaded project archive.
