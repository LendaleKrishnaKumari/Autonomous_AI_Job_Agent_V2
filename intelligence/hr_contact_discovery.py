
"""Safe HR contact candidate discovery and domain MX validation.

Generated addresses are candidates only. MX records do not verify
individual mailboxes or prove that an address belongs to HR.
"""

import re

import dns.exception
import dns.resolver

from intelligence.hr_contact_manager import register_contact


DOMAIN_PATTERN = re.compile(
    r"^(?=.{1,253}$)"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}$"
)

HR_PREFIXES = (
    "careers",
    "jobs",
    "hr",
    "recruitment",
    "talent",
)


def normalize_domain(domain):
    """Normalize and validate a company domain."""
    if not isinstance(domain, str):
        return None

    value = domain.strip().lower()

    # Accept a bare hostname only; no URL, path, port, or credentials.
    if "://" in value or "/" in value or ":" in value:
        return None

    value = value.rstrip(".")

    if not DOMAIN_PATTERN.fullmatch(value):
        return None

    return value


def check_mx_records(domain, resolver=None):
    """Check whether a domain publishes MX records."""
    normalized = normalize_domain(domain)

    if not normalized:
        return {
            "valid_domain": False,
            "has_mx": False,
            "status": "invalid_domain",
            "records": [],
        }

    resolver = resolver or dns.resolver.Resolver()

    try:
        answers = resolver.resolve(normalized, "MX")
        records = sorted(
            str(answer.exchange).rstrip(".")
            for answer in answers
        )

        return {
            "valid_domain": True,
            "has_mx": bool(records),
            "status": "mx_found" if records else "no_mx_records",
            "records": records,
        }

    except dns.resolver.NoAnswer:
        status = "no_mx_records"
    except dns.resolver.NXDOMAIN:
        status = "domain_not_found"
    except dns.resolver.NoNameservers:
        status = "dns_no_nameservers"
    except (dns.exception.Timeout, dns.resolver.LifetimeTimeout):
        status = "dns_timeout"
    except dns.exception.DNSException:
        status = "dns_error"

    return {
        "valid_domain": True,
        "has_mx": False,
        "status": status,
        "records": [],
    }


def generate_hr_candidates(company, domain):
    """Generate generic HR mailbox candidates, not verified addresses."""
    normalized_domain = normalize_domain(domain)

    if not company or not isinstance(company, str) or not company.strip():
        return {
            "success": False,
            "reason": "Company is required.",
            "candidates": [],
        }

    if not normalized_domain:
        return {
            "success": False,
            "reason": "A valid bare company domain is required.",
            "candidates": [],
        }

    candidates = [
        f"{prefix}@{normalized_domain}"
        for prefix in HR_PREFIXES
    ]

    return {
        "success": True,
        "company": company.strip(),
        "domain": normalized_domain,
        "candidates": candidates,
        "verified": False,
    }


def discover_hr_candidates(company, domain, resolver=None):
    """Check domain mail routing and register generic candidates.

    Candidates remain unverified regardless of MX status.
    """
    generated = generate_hr_candidates(company, domain)

    if not generated["success"]:
        return generated

    mx_result = check_mx_records(domain, resolver=resolver)

    if not mx_result["valid_domain"]:
        return {
            "success": False,
            "reason": "Invalid company domain.",
            "mx_check": mx_result,
            "registered": [],
        }

    registered = []

    for email in generated["candidates"]:
        result = register_contact(
            email=email,
            company=company.strip(),
            role="Potential HR mailbox",
            source=(
                "Generated email pattern; "
                f"MX status: {mx_result['status']}; "
                "not publicly confirmed"
            ),
        )

        registered.append({
            "email": email,
            "registered": result["success"],
            "contact_id": result.get("contact_id"),
            "verified": False,
            "reason": result.get("reason"),
        })

    return {
        "success": True,
        "company": company.strip(),
        "domain": generated["domain"],
        "mx_check": mx_result,
        "candidates_generated": len(generated["candidates"]),
        "registered": registered,
        "warning": (
            "Generated candidates are unverified. MX records only "
            "indicate domain-level mail routing, not mailbox existence."
        ),
    }
