# Dashboard workflow update — December 2, 2026

## Included in this update

- Added a job-detail route at `/jobs/<job_id>`.
- Job detail displays the stored description, source, employment type, salary, relevance score, and persisted score breakdown when available.
- Added a CSRF-protected `POST /jobs/<job_id>/prepare` action.
- Preparation creates a personal application record with status `prepared` and method `manual_review`.
- The action is duplicate-safe and respects the migrated `user_id` ownership model.
- The action never launches a browser, submits an external application, or sends an email.
- Added a `prepared` filter to Job Explorer.
- Added dashboard regression tests for job details, preparation, duplicate protection, unknown job IDs, and ownership after migration.

## Safety and compatibility

- Existing Flask, LangGraph, SQLite, and authentication architecture is retained.
- Existing application records and lifecycle transitions are not rewritten.
- No production database or Supabase snapshot is included or modified.
- No `.env` file or SQLite database is included in the delivery archive.

## Validation status

- Python compilation: passed in the build environment.
- Full pytest execution: not available in the build environment because Flask and its extensions are not installed and package-network access is unavailable.
- The project owner previously verified 730 tests passing before this incremental workflow change. Re-run the dashboard tests and full suite in the project's Windows virtual environment before deploying this update.
