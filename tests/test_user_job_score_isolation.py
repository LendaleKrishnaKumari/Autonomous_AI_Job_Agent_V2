import sqlite3
import pytest

from agent.nodes.scoring_nodes import persist_scored_jobs
from database import db_manager


@pytest.fixture
def isolated_score_db(tmp_path, monkeypatch):
    db_path = tmp_path / "isolated_scores.db"
    monkeypatch.setattr(db_manager, "DATABASE_PATH", db_path)
    monkeypatch.setattr(db_manager, "init_db", lambda: None)

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                email TEXT NOT NULL UNIQUE
            )
        """)
        conn.execute("""
            CREATE TABLE jobs (
                id INTEGER PRIMARY KEY,
                job_hash TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                company TEXT,
                location TEXT,
                job_url TEXT,
                source TEXT,
                description TEXT,
                employment_type TEXT,
                salary TEXT,
                relevance_score REAL,
                score_breakdown TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE user_job_scores (
                user_id INTEGER NOT NULL,
                job_id INTEGER NOT NULL,
                relevance_score REAL NOT NULL,
                score_breakdown TEXT NOT NULL DEFAULT '{}',
                scoring_version TEXT,
                scored_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, job_id),
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (job_id) REFERENCES jobs(id)
            )
        """)
        conn.executemany(
            "INSERT INTO users (id, email) VALUES (?, ?)",
            [(1, "user1@example.test"), (2, "user2@example.test")],
        )
        conn.execute("""
            INSERT INTO jobs (
                id, job_hash, title, relevance_score, score_breakdown
            )
            VALUES (10, 'shared-job-hash', 'Python Developer', 12, '{}')
        """)

    return db_path


def read_scores(db_path):
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("""
            SELECT user_id, job_id, relevance_score
            FROM user_job_scores ORDER BY user_id
        """).fetchall()
        shared = conn.execute("""
            SELECT relevance_score FROM jobs WHERE id = 10
        """).fetchone()
    return rows, shared


def test_two_users_have_independent_scores(isolated_score_db):
    job1 = {
        "job_hash": "shared-job-hash",
        "match_score": 85,
        "match_details": {"skills": 35},
        "scoring_method": "personalized",
    }
    job2 = {
        "job_hash": "shared-job-hash",
        "match_score": 62,
        "match_details": {"skills": 20},
        "scoring_method": "personalized",
    }

    assert persist_scored_jobs([job1], user_id=1) == (1, 0)
    assert persist_scored_jobs([job2], user_id=2) == (1, 0)

    rows, shared = read_scores(isolated_score_db)
    assert rows == [(1, 10, 85), (2, 10, 62)]
    assert shared == (12,)


def test_rescoring_changes_only_one_users_score(isolated_score_db):
    assert persist_scored_jobs([{
        "job_hash": "shared-job-hash",
        "match_score": 85,
        "match_details": {},
    }], user_id=1) == (1, 0)

    assert persist_scored_jobs([{
        "job_hash": "shared-job-hash",
        "match_score": 62,
        "match_details": {},
    }], user_id=2) == (1, 0)

    assert persist_scored_jobs([{
        "job_hash": "shared-job-hash",
        "match_score": 91,
        "match_details": {},
    }], user_id=1) == (1, 0)

    rows, shared = read_scores(isolated_score_db)
    assert rows == [(1, 10, 91), (2, 10, 62)]
    assert shared == (12,)


@pytest.mark.parametrize("invalid_user_id", [0, -1, True, "1"])
def test_invalid_user_ids_are_rejected(invalid_user_id):
    with pytest.raises(ValueError):
        persist_scored_jobs(
            [{"job_hash": "some-hash", "match_score": 80}],
            user_id=invalid_user_id,
        )
