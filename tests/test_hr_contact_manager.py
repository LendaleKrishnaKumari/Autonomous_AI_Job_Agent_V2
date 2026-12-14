import pytest

from database import db_manager
from intelligence import hr_contact_manager as manager


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    """Use a temporary database; never modify the project database."""
    test_db = tmp_path / "hr_contacts_test.db"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", test_db)
    db_manager.init_db()
    return test_db


def test_validate_email():
    assert manager.validate_email("hr@example.com")
    assert manager.validate_email("recruiter.name@company.co.in")
    assert not manager.validate_email("invalid-email")
    assert not manager.validate_email("hr@")
    assert not manager.validate_email("")
    assert not manager.validate_email(None)


def test_register_contact_as_unverified(isolated_db):
    result = manager.register_contact(
        email="HR@Example.com",
        company="Example Technologies",
        name="HR Team",
        role="Recruiter",
        source="Company careers page",
    )

    assert result["success"] is True
    assert result["verified"] is False

    contact = db_manager.fetch_one(

        "SELECT * FROM hr_contacts WHERE id = ?",
        (result["contact_id"],),
    )

    assert contact["email"] == "hr@example.com"
    assert contact["verified"] == 0
    assert contact["source"] == "Company careers page"


def test_reject_invalid_email(isolated_db):
    result = manager.register_contact(
        email="not-an-email",
        company="Example Technologies",
    )

    assert result["success"] is False
    assert "Invalid email" in result["reason"]


def test_reject_missing_company(isolated_db):
    result = manager.register_contact(
        email="hr@example.com",
        company=" ",
    )

    assert result["success"] is False
    assert "Company is required" in result["reason"]


def test_duplicate_contact_is_rejected(isolated_db):
    first = manager.register_contact(
        email="hr@example.com",
        company="Example Technologies",
    )
    second = manager.register_contact(
        email="HR@EXAMPLE.COM",
        company="Example Technologies",
    )

    assert first["success"] is True
    assert second["success"] is False
    assert "already exists" in second["reason"]
    assert second["contact_id"] == first["contact_id"]


def test_verify_existing_contact(isolated_db):
    registered = manager.register_contact(
        email="hr@example.com",
        company="Example Technologies",
    )

    result = manager.verify_contact(registered["contact_id"])

    assert result["success"] is True

    contact = db_manager.fetch_one(
        "SELECT verified FROM hr_contacts WHERE id = ?",
        (registered["contact_id"],),
    )
    assert contact["verified"] == 1


def test_verify_unknown_contact_fails(isolated_db):
    result = manager.verify_contact(9999)

    assert result["success"] is False
    assert "not found" in result["reason"]


def test_unverified_contact_is_not_synced(isolated_db):
    manager.register_contact(
        email="hr@example.com",
        company="Example Technologies",
    )

    result = manager.sync_verified_contacts()

    assert result["verified_contacts_found"] == 0
    assert result["new_contacts_synced"] == 0

    contacts = db_manager.fetch_all("SELECT * FROM contacts")
    assert contacts == []


def test_verified_contact_is_synced(isolated_db):
    registered = manager.register_contact(
        email="hr@example.com",
        company="Example Technologies",
        name="HR Team",
        role="Recruiter",
        source="Manually confirmed",
    )
    manager.verify_contact(registered["contact_id"])

    result = manager.sync_verified_contacts()

    assert result["verified_contacts_found"] == 1
    assert result["new_contacts_synced"] == 1

    contact = db_manager.fetch_one(
        "SELECT * FROM contacts WHERE email = ?",
        ("hr@example.com",),
    )

    assert contact["company"] == "Example Technologies"
    assert contact["verified"] == 1
    assert contact["source"] == "Manually confirmed"


def test_sync_is_idempotent(isolated_db):
    registered = manager.register_contact(
        email="hr@example.com",
        company="Example Technologies",
    )
    manager.verify_contact(registered["contact_id"])

    first = manager.sync_verified_contacts()
    second = manager.sync_verified_contacts()

    assert first["new_contacts_synced"] == 1
    assert second["new_contacts_synced"] == 0

    contacts = db_manager.fetch_all(
        "SELECT * FROM contacts WHERE email = ?",
        ("hr@example.com",),
    )
    assert len(contacts) == 1


def test_existing_contact_is_updated_without_duplicate(isolated_db):
    db_manager.execute_query(
        """
        INSERT INTO contacts (name, email, company, verified)
        VALUES (?, ?, ?, 0)
        """,
        ("Old Name", "hr@example.com", "Example Technologies"),
    )

    registered = manager.register_contact(
        email="hr@example.com",
        company="Example Technologies",
        name="Updated HR",
        role="Talent Acquisition",
        source="Confirmed company directory",
    )
    manager.verify_contact(registered["contact_id"])

    result = manager.sync_verified_contacts()

    assert result["new_contacts_synced"] == 0

    contacts = db_manager.fetch_all(
        "SELECT * FROM contacts WHERE email = ?",
        ("hr@example.com",),
    )

    assert len(contacts) == 1
    assert contacts[0]["name"] == "Updated HR"
    assert contacts[0]["verified"] == 1


def test_unverified_contact_does_not_change_sender_registry(isolated_db):
    db_manager.execute_query(
        """
        INSERT INTO contacts (name, email, company, verified)
        VALUES (?, ?, ?, 0)
        """,
        ("Existing HR", "hr@example.com", "Example Technologies"),
    )

    manager.register_contact(
        email="hr@example.com",
        company="Example Technologies",
        name="Unverified Update",
    )

    manager.sync_verified_contacts()

    contact = db_manager.fetch_one(
        "SELECT * FROM contacts WHERE email = ?",
        ("hr@example.com",),
    )

    assert contact["name"] == "Existing HR"
    assert contact["verified"] == 0

@pytest.fixture
def migrated_hr_db(tmp_path, monkeypatch):
    """Simulate the migrated multi-user HR contact schema."""
    import sqlite3

    path = tmp_path / "migrated_hr.sqlite"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", path)

    conn = sqlite3.connect(path)
    conn.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            email TEXT UNIQUE
        );
        INSERT INTO users VALUES (1, 'admin@example.test');
        INSERT INTO users VALUES (2, 'user@example.test');

        CREATE TABLE hr_contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT,
            email TEXT NOT NULL,
            company TEXT,
            role TEXT,
            source TEXT,
            verified INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id),
            UNIQUE(user_id, email, company)
        );

        CREATE TABLE contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT,
            email TEXT NOT NULL,
            company TEXT,
            role TEXT,
            source TEXT,
            verified INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id),
            UNIQUE(user_id, email)
        );
    """)
    conn.commit()
    conn.close()
    return path


def test_same_hr_contact_can_be_registered_by_two_users(migrated_hr_db):
    first = manager.register_contact(
        "hr@example.com", "Example Technologies", user_id=1
    )
    second = manager.register_contact(
        "hr@example.com", "Example Technologies", user_id=2
    )

    assert first["success"] is True
    assert second["success"] is True
    assert first["contact_id"] != second["contact_id"]

    rows = db_manager.fetch_all(
        "SELECT user_id, email FROM hr_contacts ORDER BY user_id"
    )
    assert [(row["user_id"], row["email"]) for row in rows] == [
        (1, "hr@example.com"),
        (2, "hr@example.com"),
    ]


def test_user_cannot_verify_another_users_hr_contact(migrated_hr_db):
    registered = manager.register_contact(
        "private@example.com", "Private Company", user_id=2
    )

    result = manager.verify_contact(
        registered["contact_id"], user_id=1
    )

    assert result["success"] is False
    assert "not found" in result["reason"].lower()

    contact = db_manager.fetch_one(
        "SELECT verified FROM hr_contacts WHERE id = ?",
        (registered["contact_id"],),
    )
    assert contact["verified"] == 0


def test_sync_verified_contacts_is_scoped_to_user(migrated_hr_db):
    first = manager.register_contact(
        "first@example.com", "First Company", user_id=1
    )
    second = manager.register_contact(
        "second@example.com", "Second Company", user_id=2
    )

    manager.verify_contact(first["contact_id"], user_id=1)
    manager.verify_contact(second["contact_id"], user_id=2)

    result = manager.sync_verified_contacts(user_id=1)

    assert result["verified_contacts_found"] == 1
    assert result["new_contacts_synced"] == 1

    contacts = db_manager.fetch_all(
        "SELECT user_id, email FROM contacts ORDER BY user_id"
    )
    assert [(row["user_id"], row["email"]) for row in contacts] == [
        (1, "first@example.com")
    ]


def test_sync_does_not_update_another_users_sender_contact(migrated_hr_db):
    db_manager.execute_query(
        """
        INSERT INTO contacts (user_id, name, email, company, verified)
        VALUES (2, 'User Two Existing', 'shared@example.com',
                'Shared Company', 0)
        """
    )

    registered = manager.register_contact(
        "shared@example.com",
        "Shared Company",
        name="User One HR",
        user_id=1,
    )
    manager.verify_contact(registered["contact_id"], user_id=1)

    result = manager.sync_verified_contacts(user_id=1)

    assert result["new_contacts_synced"] == 1

    other_user_contact = db_manager.fetch_one(
        "SELECT name, verified FROM contacts WHERE user_id = 2"
    )
    assert other_user_contact["name"] == "User Two Existing"
    assert other_user_contact["verified"] == 0


def test_register_contact_requires_user_id_for_migrated_db(migrated_hr_db):
    with pytest.raises(
        ValueError,
        match="user_id is required for multi-user hr_contacts operations",
    ):
        manager.register_contact(
            "missing-owner@example.com",
            "Example Technologies",
        )


def test_verify_contact_requires_user_id_for_migrated_db(migrated_hr_db):
    registered = manager.register_contact(
        "hr@example.com",
        "Example Technologies",
        user_id=1,
    )

    with pytest.raises(
        ValueError,
        match="user_id is required for multi-user hr_contacts operations",
    ):
        manager.verify_contact(registered["contact_id"])


def test_sync_requires_user_id_for_migrated_db(migrated_hr_db):
    with pytest.raises(
        ValueError,
        match="user_id is required for multi-user hr_contacts operations",
    ):
        manager.sync_verified_contacts()
