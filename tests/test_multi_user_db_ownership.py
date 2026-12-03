"""Ownership regression tests for migrated personal database tables."""
import sqlite3

import pytest
from database import db_manager


@pytest.fixture
def owned_db(tmp_path, monkeypatch):
    path = tmp_path / "owned.sqlite"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", path)
    conn = sqlite3.connect(path)
    conn.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE);
        INSERT INTO users VALUES (1, 'admin@example.test');
        INSERT INTO users VALUES (2, 'user@example.test');
        CREATE TABLE jobs (id INTEGER PRIMARY KEY, title TEXT);
        INSERT INTO jobs VALUES (10, 'Engineer');
        CREATE TABLE applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL, job_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', application_method TEXT,
            applied_at TEXT, confirmation_reference TEXT, notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, job_id), FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(job_id) REFERENCES jobs(id)
        );
        CREATE TABLE application_status_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, application_id INTEGER NOT NULL,
            previous_status TEXT, new_status TEXT NOT NULL, notes TEXT,
            changed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(application_id) REFERENCES applications(id)
        );
        CREATE TABLE agent_memory (
            user_id INTEGER NOT NULL, memory_key TEXT NOT NULL, memory_value TEXT,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id, memory_key), FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE contacts (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            email TEXT
        );
        INSERT INTO contacts VALUES (1, 1, 'admin@example.test');
        INSERT INTO contacts VALUES (2, 2, 'user@example.test');
        CREATE TABLE emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            contact_id INTEGER,
            recipient_email TEXT,
            job_id INTEGER,
            subject TEXT,
            body TEXT,
            email_type TEXT,
            status TEXT DEFAULT 'draft',
            sent_at TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE hr_contacts (id INTEGER PRIMARY KEY, user_id INTEGER, email TEXT);
        INSERT INTO hr_contacts VALUES (1, 1, 'admin-hr@example.test');
        INSERT INTO hr_contacts VALUES (2, 2, 'user-hr@example.test');
        CREATE TABLE drip_outreach (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            hr_contact_id INTEGER NOT NULL, job_id INTEGER, follow_up_number INTEGER,
            subject TEXT, body TEXT, status TEXT DEFAULT 'draft',
            UNIQUE(user_id, hr_contact_id, job_id, follow_up_number)
        );
    """)
    conn.commit()
    conn.close()
    return path


def test_applications_are_isolated_by_user(owned_db):
    first = db_manager.create_application(10, user_id=1)
    second = db_manager.create_application(10, user_id=2)
    assert first and second and first != second
    assert db_manager.get_application_by_job_id(10, user_id=1)["id"] == first
    assert db_manager.get_application_by_job_id(10, user_id=2)["id"] == second
    with pytest.raises(ValueError, match="user_id is required"):
        db_manager.get_application_by_job_id(10)


def test_application_history_is_user_scoped(owned_db):
    app_id = db_manager.create_application(10, status="prepared", user_id=2)
    assert db_manager.transition_application_status(10, "applied", user_id=2)
    assert len(db_manager.get_application_status_history(app_id, user_id=2)) == 1
    assert db_manager.get_application_status_history(app_id, user_id=1) == []
    assert db_manager.get_all_application_status_history(user_id=1) == []


def test_memory_is_user_scoped(owned_db):
    db_manager.set_memory("theme", "admin", user_id=1)
    db_manager.set_memory("theme", "member", user_id=2)
    assert db_manager.get_memory("theme", user_id=1) == "admin"
    assert db_manager.get_memory("theme", user_id=2) == "member"
    assert len(db_manager.get_all_memory(user_id=1)) == 1
    db_manager.delete_memory("theme", user_id=2)
    assert db_manager.get_memory("theme", user_id=2) is None
    assert db_manager.get_memory("theme", user_id=1) == "admin"


def test_email_draft_and_status_updates_are_user_scoped(owned_db):
    first = db_manager.create_email_draft(None, "a@example.test", 10, "A", "Body", "application", user_id=1)
    second = db_manager.create_email_draft(None, "b@example.test", 10, "B", "Body", "application", user_id=2)
    assert db_manager.claim_email_draft(first, "a@example.test", user_id=1)
    assert not db_manager.claim_email_draft(first, "a@example.test", user_id=2)
    assert db_manager.mark_email_sent(first, "2026-12-02T10:00:00", "a@example.test", user_id=1) == 1
    assert db_manager.mark_email_failed(second, user_id=1) == 0
    assert db_manager.claim_email_draft(second, "b@example.test", user_id=2)
    assert db_manager.mark_email_failed(second, user_id=2) == 1


def test_drip_outreach_is_user_scoped(owned_db):
    first = db_manager.create_drip_outreach(1, 10, 1, "A", "Body", user_id=1)
    second = db_manager.create_drip_outreach(2, 10, 1, "B", "Body", user_id=2)

    assert first and second and first != second

    assert db_manager.create_drip_outreach(
        1, 10, 1, "A", "Body", user_id=1
    ) is None


def test_email_draft_rejects_another_users_contact(owned_db):
    with pytest.raises(ValueError, match="(?i)contact"):
        db_manager.create_email_draft(
            2,
            "user@example.test",
            10,
            "Unauthorized",
            "Body",
            "application",
            user_id=1,
        )


def test_drip_outreach_rejects_another_users_hr_contact(owned_db):
    with pytest.raises(ValueError, match="contact"):
        db_manager.create_drip_outreach(
            2,
            10,
            1,
            "Unauthorized",
            "Body",
            user_id=1,
        )
def test_user_cannot_update_another_users_application(owned_db):
    db_manager.create_application(10, status="pending", user_id=2)

    result = db_manager.update_application_status(
        10, "applied", notes="Unauthorized update", user_id=1
    )

    assert result is False

    application = db_manager.get_application_by_job_id(10, user_id=2)
    assert application["status"] == "pending"


def test_user_cannot_transition_another_users_application(owned_db):
    db_manager.create_application(10, status="prepared", user_id=2)

    result = db_manager.transition_application_status(
        10, "applied", user_id=1
    )

    assert result is False

    application = db_manager.get_application_by_job_id(10, user_id=2)
    assert application["status"] == "prepared"


def test_user_cannot_insert_history_for_another_users_application(owned_db):
    app_id = db_manager.create_application(
        10, status="prepared", user_id=2
    )

    result = db_manager.record_application_status_change(
        app_id,
        "prepared",
        "applied",
        "Unauthorized history entry",
        user_id=1,
    )

    assert result is None
    assert db_manager.get_application_status_history(
        app_id, user_id=2
    ) == []