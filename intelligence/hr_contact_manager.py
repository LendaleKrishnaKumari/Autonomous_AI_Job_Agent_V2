"""Safe HR contact registration, verification, and synchronization."""

import re

from database import db_manager


EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)


def validate_email(email):
    """Validate a basic email address format."""
    if not isinstance(email, str):
        return False

    return bool(EMAIL_PATTERN.fullmatch(email.strip()))


def register_contact(
    email,
    company,
    name=None,
    role=None,
    source=None,
):
    """Register a new HR contact as unverified."""
    if not validate_email(email):
        return {"success": False, "reason": "Invalid email address."}

    if not company or not company.strip():
        return {"success": False, "reason": "Company is required."}

    normalized_email = email.strip().lower()
    normalized_company = company.strip()

    db_manager.init_db()

    existing = db_manager.fetch_one(
        """
        SELECT id, verified
        FROM hr_contacts
        WHERE lower(email) = lower(?)
          AND lower(company) = lower(?)
        LIMIT 1
        """,
        (normalized_email, normalized_company),
    )

    if existing:
        return {
            "success": False,
            "reason": "Contact already exists.",
            "contact_id": existing["id"],
            "verified": bool(existing["verified"]),
        }

    contact_id = db_manager.execute_query(
        """
        INSERT INTO hr_contacts (
            name, email, company, role, source, verified
        )
        VALUES (?, ?, ?, ?, ?, 0)
        """,
        (
            name.strip() if name else None,
            normalized_email,
            normalized_company,
            role.strip() if role else None,
            source.strip() if source else None,
        ),
    )

    return {
        "success": True,
        "contact_id": contact_id,
        "verified": False,
    }


def verify_contact(contact_id):
    """Explicitly mark an existing contact as verified."""
    db_manager.init_db()

    existing = db_manager.fetch_one(
        "SELECT id FROM hr_contacts WHERE id = ?",
        (contact_id,),
    )

    if not existing:
        return {"success": False, "reason": "Contact not found."}

    db_manager.execute_query(
        "UPDATE hr_contacts SET verified = 1 WHERE id = ?",
        (contact_id,),
    )

    return {"success": True, "contact_id": contact_id}


def sync_verified_contacts():
    """Copy verified HR contacts into the sender's contacts table."""
    db_manager.init_db()

    verified_contacts = db_manager.fetch_all(
        """
        SELECT name, email, company, role, source
        FROM hr_contacts
        WHERE verified = 1
        """
    )

    synced = 0

    for contact in verified_contacts:
        if not validate_email(contact["email"]):
            continue

        existing = db_manager.fetch_one(
            """
            SELECT id
            FROM contacts
            WHERE lower(email) = lower(?)
              AND lower(company) = lower(?)
            LIMIT 1
            """,
            (contact["email"], contact["company"]),
        )

        if existing:
            db_manager.execute_query(
                """
                UPDATE contacts
                SET verified = 1,
                    name = ?,
                    role = ?,
                    source = ?
                WHERE id = ?
                """,
                (
                    contact["name"],
                    contact["role"],
                    contact["source"],
                    existing["id"],
                ),
            )
            continue

        db_manager.execute_query(
            """
            INSERT INTO contacts (
                name, email, company, role, source, verified
            )
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (
                contact["name"],
                contact["email"].strip().lower(),
                contact["company"],
                contact["role"],
                contact["source"],
            ),
        )
        synced += 1

    return {
        "verified_contacts_found": len(verified_contacts),
        "new_contacts_synced": synced,
    }
