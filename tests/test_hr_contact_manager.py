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
