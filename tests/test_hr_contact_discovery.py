
import pytest

from database import db_manager
from intelligence import hr_contact_discovery as discovery


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    test_db = tmp_path / "hr_discovery_test.db"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", test_db)
    db_manager.init_db()
    return test_db


class FakeAnswer:
    def __init__(self, exchange):
        self.exchange = exchange


class FakeResolver:
    def __init__(self, answers=None, error=None):
        self.answers = answers or []
        self.error = error

    def resolve(self, domain, record_type):
        assert record_type == "MX"

        if self.error:
            raise self.error

        return self.answers


def test_normalize_domain():
    assert discovery.normalize_domain("Example.COM") == "example.com"
    assert discovery.normalize_domain("example.com.") == "example.com"
    assert discovery.normalize_domain("https://example.com") is None
    assert discovery.normalize_domain("example.com/path") is None
    assert discovery.normalize_domain(None) is None


def test_check_mx_records_found():
    resolver = FakeResolver([
        FakeAnswer("mail.example.com."),
        FakeAnswer("backup.example.com."),
    ])

    result = discovery.check_mx_records(
        "example.com",
        resolver=resolver,
    )

    assert result["valid_domain"] is True
    assert result["has_mx"] is True
    assert result["status"] == "mx_found"
    assert result["records"] == [
        "backup.example.com",
        "mail.example.com",
    ]


def test_check_mx_records_no_answer():
    resolver = FakeResolver(
        error=discovery.dns.resolver.NoAnswer()
    )

    result = discovery.check_mx_records(
        "example.com",
        resolver=resolver,
    )

    assert result["has_mx"] is False
    assert result["status"] == "no_mx_records"


def test_check_mx_records_domain_not_found():
    resolver = FakeResolver(
        error=discovery.dns.resolver.NXDOMAIN()
    )

    result = discovery.check_mx_records(
        "example.com",
        resolver=resolver,
    )

    assert result["has_mx"] is False
    assert result["status"] == "domain_not_found"


def test_invalid_domain_does_not_query_dns():
    resolver = FakeResolver()

    result = discovery.check_mx_records(
        "https://example.com",
        resolver=resolver,
    )

    assert result["valid_domain"] is False
    assert result["status"] == "invalid_domain"


def test_generate_hr_candidates():
    result = discovery.generate_hr_candidates(
        "Example Technologies",
        "example.com",
    )

    assert result["success"] is True
    assert result["verified"] is False
    assert "hr@example.com" in result["candidates"]
    assert "careers@example.com" in result["candidates"]


def test_generate_candidates_reject_invalid_domain():
    result = discovery.generate_hr_candidates(
        "Example Technologies",
        "https://example.com",
    )

    assert result["success"] is False
    assert result["candidates"] == []


def test_generate_candidates_requires_company():
    result = discovery.generate_hr_candidates(
        " ",
        "example.com",
    )

    assert result["success"] is False


def test_discovery_registers_only_unverified_candidates(
    isolated_db,
    monkeypatch,
):
    resolver = FakeResolver([
        FakeAnswer("mail.example.com."),
    ])

    result = discovery.discover_hr_candidates(
        "Example Technologies",
        "example.com",
        resolver=resolver,
    )

    assert result["success"] is True
    assert result["candidates_generated"] == 5
    assert len(result["registered"]) == 5

    contacts = db_manager.fetch_all(
        "SELECT * FROM hr_contacts"
    )

    assert len(contacts) == 5
    assert all(contact["verified"] == 0 for contact in contacts)
    assert all(
        item["verified"] is False
        for item in result["registered"]
    )


def test_discovery_does_not_register_invalid_domain(isolated_db):
    result = discovery.discover_hr_candidates(
        "Example Technologies",
        "invalid-domain",
    )

    assert result["success"] is False
    assert db_manager.fetch_all(
        "SELECT * FROM hr_contacts"
    ) == []


def test_mx_failure_does_not_mark_candidates_verified(
    isolated_db,
):
    resolver = FakeResolver(
        error=discovery.dns.resolver.NoAnswer()
    )

    result = discovery.discover_hr_candidates(
        "Example Technologies",
        "example.com",
        resolver=resolver,
    )

    assert result["success"] is True
    assert result["mx_check"]["has_mx"] is False

    contacts = db_manager.fetch_all(
        "SELECT * FROM hr_contacts"
    )

    assert len(contacts) == 5
    assert all(contact["verified"] == 0 for contact in contacts)
