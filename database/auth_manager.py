"""
Authentication manager with role-aware accounts and protected admin bootstrap.

Public registrations always receive the "user" role. Administrator creation is
available only through the one-time bootstrap function and requires a configured
email plus a secret token supplied through environment variables.
"""
import os
import secrets
import sqlite3

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from database import db_manager


class User(UserMixin):
    def __init__(self, user_id, email, password_hash, role="user",
                 is_active=True, created_at=None):
        self.id = str(user_id)
        self.email = email
        self.password_hash = password_hash
        self.role = role
        self._is_active = bool(is_active)
        self.created_at = created_at

    @property
    def is_active(self):
        return self._is_active

    @property
    def is_admin(self):
        return self.role == "admin"


def init_auth_db():
    with db_manager.get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user'
                    CHECK (role IN ('admin', 'user')),
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        columns = {r["name"] for r in conn.execute(
            "PRAGMA table_info(users)"
        ).fetchall()}
        if "role" not in columns:
            conn.execute(
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'"
            )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")


def _row_to_user(row):
    if row is None:
        return None
    keys = set(row.keys())
    return User(
        user_id=row["id"],
        email=row["email"],
        password_hash=row["password_hash"],
        role=row["role"] if "role" in keys else "user",
        is_active=row["is_active"],
        created_at=row["created_at"],
    )


def create_user(email, password):
    """Create an ordinary account. Role cannot be supplied by a registrant."""
    if not isinstance(email, str) or not isinstance(password, str):
        raise ValueError("Email and password must be valid strings.")
    normalized = email.strip().lower()
    if not normalized or not password:
        raise ValueError("Email and password are required.")
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")
    init_auth_db()
    try:
        with db_manager.get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO users (email, password_hash, role) VALUES (?, ?, 'user')",
                (normalized, generate_password_hash(password)),
            )
            user_id = cur.lastrowid
        return get_user_by_id(user_id)
    except sqlite3.IntegrityError as exc:
        raise ValueError("An account with this email already exists.") from exc


def bootstrap_admin(email, password, token):
    """
    Create or promote the configured administrator once.

    Required environment:
      ADMIN_EMAIL=lendaleammu@gmail.com
      ADMIN_BOOTSTRAP_TOKEN=<long random secret>

    The token is compared in constant time. The bootstrap token should be
    removed from the environment after successful setup.
    """
    configured_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    configured_token = os.getenv("ADMIN_BOOTSTRAP_TOKEN", "")
    supplied_email = email.strip().lower() if isinstance(email, str) else ""
    if not configured_email or supplied_email != configured_email:
        raise PermissionError("Email is not the configured administrator.")
    if not configured_token or not isinstance(token, str) or not secrets.compare_digest(
        token, configured_token
    ):
        raise PermissionError("Invalid administrator bootstrap token.")
    if len(password or "") < 12:
        raise ValueError("Password must contain at least 12 characters.")

    init_auth_db()
    password_hash = generate_password_hash(password)
    with db_manager.get_connection() as conn:
        existing = conn.execute(
            "SELECT id, role FROM users WHERE email = ?", (configured_email,)
        ).fetchone()
        if existing and existing["role"] == "admin":
            raise ValueError("Administrator bootstrap has already been completed.")
        if existing:
            conn.execute("""
                UPDATE users
                SET role='admin', password_hash=?, is_active=1,
                    updated_at=CURRENT_TIMESTAMP
                WHERE id=?
            """, (password_hash, existing["id"]))
            user_id = existing["id"]
        else:
            cur = conn.execute("""
                INSERT INTO users (email, password_hash, role)
                VALUES (?, ?, 'admin')
            """, (configured_email, password_hash))
            user_id = cur.lastrowid
    return get_user_by_id(user_id)


def get_user_by_id(user_id):
    init_auth_db()
    with db_manager.get_connection() as conn:
        row = conn.execute("""
            SELECT id, email, password_hash, role, is_active, created_at
            FROM users WHERE id=?
        """, (user_id,)).fetchone()
    return _row_to_user(row)


def get_user_by_email(email):
    if not isinstance(email, str) or not email.strip():
        return None
    init_auth_db()
    with db_manager.get_connection() as conn:
        row = conn.execute("""
            SELECT id, email, password_hash, role, is_active, created_at
            FROM users WHERE email=?
        """, (email.strip().lower(),)).fetchone()
    return _row_to_user(row)


def verify_user_password(user, password):
    return bool(
        user and isinstance(password, str) and password
        and check_password_hash(user.password_hash, password)
    )
