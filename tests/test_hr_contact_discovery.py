
import pytest

from database import db_manager
from intelligence import hr_contact_discovery as discovery


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    test_db = tmp_path / "hr_discovery_test.db"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", test_db)
    db_manager.init_db()
    return test_db

@pytest.fixture
def migrated_discovery_db(tmp_path, monkeypatch):
    """Create a multi-user database for HR discovery tests."""
    import sqlite3

    path = tmp_path / "migrated_discovery.sqlite"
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


class FakeHunterResponse:
    def __init__(self, payload, status_error=None):
        self.payload = payload
        self.status_error = status_error

    def raise_for_status(self):
        if self.status_error:
            raise self.status_error

    def json(self):
        return self.payload


class FakeHunterSession:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error:
            raise self.error
        return self.response


def test_hunter_search_filters_and_validates_results(monkeypatch):
    monkeypatch.setattr(
        discovery.settings, "HUNTER_API_KEY", "test-key", raising=False
    )
    monkeypatch.setattr(
        discovery.settings, "HUNTER_API_TIMEOUT_SECONDS", 5, raising=False
    )

    session = FakeHunterSession(
        FakeHunterResponse({
            "data": {
                "emails": [
                    {
                        "value": "recruiter@example.com",
                        "position": "Talent Acquisition Manager",
                        "department": "HR",
                        "provenance": "public",
                        "confidence": 91,
                        "sources": [{"domain": "example.com"}],
                    },
                    {
                        "value": "finance@example.com",
                        "position": "Accountant",
                        "department": "finance",
                    },
                    {
                        "value": "hr@other.com",
                        "department": "HR",
                    },
                    {
                        "value": "invalid-email",
                        "department": "HR",
                    },
                    {
                        "value": "recruiter@example.com",
                        "department": "HR",
                    },
                ]
            }
        })
    )

    result = discovery.search_hunter_domain(
        "Example.com", session=session
    )

    assert result["success"] is True
    assert result["provider"] == "hunter"
    assert len(result["candidates"]) == 1

    candidate = result["candidates"][0]
    assert candidate["email"] == "recruiter@example.com"
    assert candidate["verified"] is False
    assert candidate["confidence"] == 91

    url, kwargs = session.calls[0]
    assert url == "https://api.hunter.io/v2/domain-search"
    assert kwargs["headers"]["X-API-KEY"] == "test-key"
    assert kwargs["params"]["domain"] == "example.com"
    assert kwargs["timeout"] == 5


def test_hunter_search_requires_api_key(monkeypatch):
    monkeypatch.setattr(
        discovery.settings, "HUNTER_API_KEY", "", raising=False
    )

    session = FakeHunterSession()

    result = discovery.search_hunter_domain(
        "example.com", session=session
    )

    assert result["success"] is False
    assert result["candidates"] == []
    assert session.calls == []


def test_hunter_request_failure_returns_safe_error(monkeypatch):
    import requests

    monkeypatch.setattr(
        discovery.settings, "HUNTER_API_KEY", "test-key", raising=False
    )

    session = FakeHunterSession(
        error=requests.Timeout("simulated timeout")
    )

    result = discovery.search_hunter_domain(
        "example.com", session=session
    )

    assert result["success"] is False
    assert "Timeout" in result["reason"]
    assert "test-key" not in result["reason"]


def test_discovery_falls_back_when_hunter_fails(
    isolated_db, monkeypatch
):
    resolver = FakeResolver([
        FakeAnswer("mail.example.com."),
    ])

    monkeypatch.setattr(
        discovery,
        "check_mx_records",
        lambda domain, resolver=None: {
            "valid_domain": True,
            "has_mx": True,
            "status": "mx_found",
            "records": ["mail.example.com"],
        },
    )
    monkeypatch.setattr(
        discovery,
        "search_hunter_domain",
        lambda domain, company=None: {
            "success": False,
            "reason": "simulated provider failure",
            "candidates": [],
        },
    )

    result = discovery.discover_hr_candidates(
        "Example Technologies",
        "example.com",
        resolver=resolver,
        user_id=None,
    )

    assert result["success"] is True
    assert result["discovery_method"] == "pattern_fallback"
    assert result["provider_error"] == "simulated provider failure"
    assert result["candidates_generated"] == 5
    assert len(result["registered"]) == 5

    contacts = db_manager.fetch_all(
        "SELECT * FROM hr_contacts"
    )
    assert len(contacts) == 5
    assert all(contact["verified"] == 0 for contact in contacts)

def test_discovery_registers_hunter_candidates_for_correct_user(
    migrated_discovery_db, monkeypatch
):
    """Hunter candidates should be registered under the requesting user."""
    import sqlite3

    monkeypatch.setattr(
        discovery,
        "check_mx_records",
        lambda domain, resolver=None: {
            "valid_domain": True,
            "has_mx": True,
            "status": "mx_found",
            "records": ["mx.example.test"],
        },
    )

    monkeypatch.setattr(
        discovery,
        "search_hunter_domain",
        lambda domain, company=None, session=None: {
            "success": True,
            "candidates": [
                {
                    "email": "hr@example.com",
                    "name": "HR Team",
                    "role": "HR",
                    "source": "Hunter",
                    "provenance": "hunter_domain_search",
                    "confidence": "high",
                    "source_domains": ["example.com"],
                }
            ],
        },
    )

    result = discovery.discover_hr_candidates(
        company="Example Company",
        domain="example.com",
        user_id=1,
    )

    assert result["success"] is True
    assert len(result["registered"]) == 1
    assert result["registered"][0]["registered"] is True

    conn = sqlite3.connect(migrated_discovery_db)
    row = conn.execute(
        """
        SELECT user_id, email, verified, source
        FROM hr_contacts
        WHERE email = ?
        """,
        ("hr@example.com",),
    ).fetchone()
    conn.close()

    assert row is not None
    assert row[0] == 1
    assert row[1] == "hr@example.com"
    assert row[2] == 0
    assert "hunter" in row[3].lower()