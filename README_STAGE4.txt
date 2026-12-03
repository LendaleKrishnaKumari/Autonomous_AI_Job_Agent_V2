# Stage 4 — Dashboard Authentication Patch

## Included files
- `dashboard/app.py`
- `dashboard/templates/dashboard.html`
- `dashboard/templates/login.html`
- `dashboard/templates/register.html`
- `tests/test_dashboard.py` (updates the existing dashboard fixture to sign in as a test admin)
- Authentication/access-control tests appended to `tests/test_dashboard.py`

## Apply
1. Keep the backup created at `backups/stage4_dashboard_backup_20261202`.
2. Extract this ZIP into the project root, preserving folders, and allow overwrite for the listed files.
3. Do not run `database/migrate_multi_user.py` yet.
4. Run:
   ```powershell
   python -m py_compile .\dashboard\app.py .\tests\test_dashboard.py .\tests\test_dashboard_auth.py
   pytest .\tests\test_dashboard.py .\tests\test_dashboard_auth.py -q
   ```

## Security behavior
- `/login`, `/register`, and `/health` are public.
- All dashboard pages require login.
- `/logs`, `/reports`, and report file access require admin.
- Registration always creates `user` role; admin creation remains only through protected `bootstrap_admin`.
- CSRF protection is enabled for form posts.
- Login and registration are rate limited.
- Personal tables are queried by `user_id` after migration.
- Before migration, only an admin can view legacy personal records; ordinary users receive HTTP 503 on personal-data pages. This avoids exposing legacy records to newly registered users.
- Jobs and runs remain shared.
- The existing dashboard visual design is preserved.

## Environment
Set a unique `FLASK_SECRET_KEY` of at least 32 characters in Render. Production startup intentionally fails if it is missing or too short.
For HTTPS production, keep `SESSION_COOKIE_SECURE=true` (default when `RENDER=true`).

## Important
This patch is based on the exact dashboard/auth/database source files supplied in this conversation. It has not been executed against your local Windows project or original database. Validate the targeted tests first. Do not migrate the original database until the test database migration and restore/backup validation are completed.
