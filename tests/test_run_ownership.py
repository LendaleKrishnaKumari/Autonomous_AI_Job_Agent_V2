import pytest

from database import db_manager, auth_manager
from database.migrate_multi_user import migrate_database as migrate_v1
from database.migrate_user_job_scores import migrate_database as migrate_v2
from database.migrate_run_ownership import migrate_database as migrate_v3


@pytest.fixture
def two_users(tmp_path, monkeypatch):
    test_db = tmp_path / "run_ownership_test.db"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", test_db)

    db_manager.init_db()

    monkeypatch.setenv("ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_TOKEN", "test-bootstrap-token")

    admin = auth_manager.bootstrap_admin(
        "admin@example.com",
        "TestAdminPassword123!",
        "test-bootstrap-token",
    )

    migrate_v1(database_path=test_db, admin_user_id=admin.id)
    migrate_v2(database_path=test_db)
    migrate_v3(database_path=test_db)

    user_a = auth_manager.create_user(
        "user-a@example.com", "UserAPassword123!"
    )
    user_b = auth_manager.create_user(
        "user-b@example.com", "UserBPassword123!"
    )

    return user_a, user_b


def test_users_can_only_retrieve_their_own_runs(two_users):
    user_a, user_b = two_users

    run_a = db_manager.start_run(user_id=user_a.id)
    run_b = db_manager.start_run(user_id=user_b.id)

    assert db_manager.get_latest_run(user_id=user_a.id)["id"] == run_a
    assert db_manager.get_latest_run(user_id=user_b.id)["id"] == run_b


def test_user_cannot_finish_another_users_run(two_users):
    user_a, user_b = two_users

    run_a = db_manager.start_run(user_id=user_a.id)

    db_manager.finish_run(
        run_a,
        status="failed",
        error_message="Unauthorized attempt",
        user_id=user_b.id,
    )

    run = db_manager.fetch_one(
        "SELECT * FROM runs WHERE id = ?", (run_a,)
    )

    assert run["status"] == "running"
    assert run["error_message"] is None

    db_manager.finish_run(
        run_a,
        status="completed",
        user_id=user_a.id,
    )

    run = db_manager.fetch_one(
        "SELECT * FROM runs WHERE id = ?", (run_a,)
    )
    assert run["status"] == "completed"


def test_system_level_runs_remain_separate(two_users):
    user_a, user_b = two_users

    system_run = db_manager.start_run()
    user_run = db_manager.start_run(user_id=user_a.id)

    db_manager.finish_run(system_run, status="completed")

    system_record = db_manager.fetch_one(
        "SELECT * FROM runs WHERE id = ?", (system_run,)
    )
    user_record = db_manager.fetch_one(
        "SELECT * FROM runs WHERE id = ?", (user_run,)
    )

    assert system_record["user_id"] is None
    assert system_record["status"] == "completed"
    assert user_record["user_id"] == int(user_a.id)
    assert user_record["status"] == "running"

    assert db_manager.get_latest_run(user_id=user_b.id) is None


def test_authenticated_run_requires_existing_user(two_users):
    with pytest.raises(ValueError, match="Unknown user_id"):
        db_manager.start_run(user_id=999999)
