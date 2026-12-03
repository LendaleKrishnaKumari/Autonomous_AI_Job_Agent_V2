# Dashboard Workspace V2

## Added
- SaaS-style blue/white responsive dashboard styling.
- Candidate profile and job preference management per authenticated user.
- PDF resume upload/replace with 5 MB size limit and PDF signature check.
- Owner-scoped resume download endpoint.
- Job Explorer filters for location, employment type, and minimum AI score.

## Safety
- Existing Flask-Login authentication and CSRF protection remain enabled.
- Resume files are stored in a user-specific directory.
- The download route checks the signed-in user's directory and database row.
- No external application submission or email sending was added.
- Filters search the existing local jobs table; scraping remains a separate pipeline operation.

## Validation performed in build environment
- Python compileall: passed.
- Jinja template parse: passed.
- Full pytest could not be executed in this build environment because Flask is not installed here. Run the project's test suite in its configured `.venv` after extracting this update.
