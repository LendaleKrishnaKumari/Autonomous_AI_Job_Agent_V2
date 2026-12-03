import pytest

from database import db_manager
from database import auth_manager


@pytest.fixture
def auth_database(tmp_path, monkeypatch):
    """Use an isolated temporary database for authentication tests."""

    test_db = tmp_path / "test_auth.db"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", test_db)

    auth_manager.init_auth_db()

    return test_db


def test_auth_table_creation(auth_database):
    assert auth_database.exists()

    with db_manager.get_connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

    assert "users" in tables


def test_create_user_and_password_hashing(auth_database):
    user = auth_manager.create_user(
        "TestUser@example.com",
        "StrongTestPassword123!"
    )

    assert user is not None
    assert user.email == "testuser@example.com"
    assert user.password_hash != "StrongTestPassword123!"
    assert auth_manager.verify_user_password(
        user,
        "StrongTestPassword123!"
    )


def test_password_verification_rejects_wrong_password(auth_database):
    user = auth_manager.create_user(
        "wrongpass@example.com",
        "CorrectPassword123!"
    )

    assert not auth_manager.verify_user_password(
        user,
        "IncorrectPassword123!"
    )


def test_email_lookup_is_case_insensitive(auth_database):
    created = auth_manager.create_user(
        "CaseTest@example.com",
        "StrongTestPassword123!"
    )

    retrieved = auth_manager.get_user_by_email(
        "CASETEST@EXAMPLE.COM"
    )

    assert retrieved is not None
    assert retrieved.id == created.id


def test_duplicate_email_is_rejected(auth_database):
    auth_manager.create_user(
        "duplicate@example.com",
        "StrongTestPassword123!"
    )

    with pytest.raises(ValueError, match="already exists"):
        auth_manager.create_user(
            "DUPLICATE@example.com",
            "AnotherPassword123!"
        )


def test_empty_credentials_are_rejected(auth_database):
    with pytest.raises(ValueError):
        auth_manager.create_user("", "Password123!")

    with pytest.raises(ValueError):
        auth_manager.create_user("empty@example.com", "")


def test_user_lookup_by_id(auth_database):
    created = auth_manager.create_user(
        "lookup@example.com",
        "StrongTestPassword123!"
    )

    retrieved = auth_manager.get_user_by_id(created.id)

    assert retrieved is not None
    assert retrieved.email == created.email


def test_missing_user_returns_none(auth_database):
    assert auth_manager.get_user_by_id(999999) is None
    assert auth_manager.get_user_by_email("missing@example.com") is None


def test_inactive_user_is_not_active(auth_database):
    user = auth_manager.create_user(
        "inactive@example.com",
        "StrongTestPassword123!"
    )

    with db_manager.get_connection() as conn:
        conn.execute(
            "UPDATE users SET is_active = 0 WHERE id = ?",
            (user.id,)
        )

    inactive_user = auth_manager.get_user_by_id(user.id)

    assert inactive_user is not None
    assert inactive_user.is_active is False
