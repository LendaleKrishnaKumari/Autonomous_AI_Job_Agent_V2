"""Safe HR contact registration, verification, and synchronization."""

import re

from database import db_manager


EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)


def validate_email(email):
    """Validate a basic email address."""
    if not isinstance(email, str):
        return False
    return bool(EMAIL_PATTERN.fullmatch(email.strip()))


def register_contact(
    email,
    company,
    name=None,
    role=None,
    source=None,
    user_id=None,
):
    """Register an unverified HR contact for the specified owner."""
    if not validate_email(email):
        return {"success": False, "reason": "Invalid email address."}

    if not company or not company.strip():
        return {"success": False, "reason": "Company is required."}

    normalized_email = email.strip().lower()
    normalized_company = company.strip()

    db_manager.init_db()
    scoped = db_manager.require_user_scope("hr_contacts", user_id)

    owner_clause = " AND user_id = ?" if scoped else ""
    parameters = [normalized_email, normalized_company]
    if scoped:
        parameters.append(user_id)

    existing = db_manager.fetch_one(
        f"""
        SELECT id, verified
        FROM hr_contacts
        WHERE lower(email) = lower(?)
          AND lower(company) = lower(?)
          {owner_clause}
        LIMIT 1
        """,
        tuple(parameters),
    )

    if existing:
        return {
            "success": False,
            "reason": "Contact already exists.",
            "contact_id": existing["id"],
            "verified": bool(existing["verified"]),
        }

    if scoped:
        contact_id = db_manager.execute_query(
            """
            INSERT INTO hr_contacts (
                user_id, name, email, company, role, source, verified
            )
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (
                user_id,
                name.strip() if name else None,
                normalized_email,
                normalized_company,
                role.strip() if role else None,
                source.strip() if source else None,
            ),
        )
    else:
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


def verify_contact(contact_id, user_id=None):
    """Verify a contact only when it belongs to the specified owner."""
    db_manager.init_db()
    scoped = db_manager.require_user_scope("hr_contacts", user_id)

    owner_clause = " AND user_id = ?" if scoped else ""
    parameters = (contact_id, user_id) if scoped else (contact_id,)

    existing = db_manager.fetch_one(
        f"""
        SELECT id
        FROM hr_contacts
        WHERE id = ? {owner_clause}
        """,
        parameters,
    )

    if not existing:
        return {"success": False, "reason": "Contact not found."}

    db_manager.execute_query(
        f"""
        UPDATE hr_contacts
        SET verified = 1
        WHERE id = ? {owner_clause}
        """,
        parameters,
    )

    return {"success": True, "contact_id": contact_id}


def sync_verified_contacts(user_id=None):
    """Copy only this owner's verified HR contacts into their sender registry."""
    db_manager.init_db()

    hr_scoped = db_manager.require_user_scope("hr_contacts", user_id)
    contacts_scoped = db_manager.require_user_scope("contacts", user_id)

    hr_owner_clause = " AND user_id = ?" if hr_scoped else ""
    hr_parameters = (user_id,) if hr_scoped else ()

    verified_contacts = db_manager.fetch_all(
        f"""
        SELECT name, email, company, role, source
        FROM hr_contacts
        WHERE verified = 1 {hr_owner_clause}
        """,
        hr_parameters,
    )

    synced = 0

    for contact in verified_contacts:
        if not validate_email(contact["email"]):
            continue

        if contacts_scoped:
            existing = db_manager.fetch_one(
                """
                SELECT id
                FROM contacts
                WHERE user_id = ?
                  AND lower(email) = lower(?)
                LIMIT 1
                """,
                (user_id, contact["email"]),
            )
        else:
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
            if contacts_scoped:
                db_manager.execute_query(
                    """
                    UPDATE contacts
                    SET verified = 1,
                        name = ?,
                        company = ?,
                        role = ?,
                        source = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (
                        contact["name"],
                        contact["company"],
                        contact["role"],
                        contact["source"],
                        existing["id"],
                        user_id,
                    ),
                )
            else:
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

        if contacts_scoped:
            db_manager.execute_query(
                """
                INSERT INTO contacts (
                    user_id, name, email, company, role, source, verified
                )
                VALUES (?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    user_id,
                    contact["name"],
                    contact["email"].strip().lower(),
                    contact["company"],
                    contact["role"],
                    contact["source"],
                ),
            )
        else:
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
