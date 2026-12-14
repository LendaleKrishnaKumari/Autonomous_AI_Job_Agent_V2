"""Safe HR contact discovery using Hunter and pattern fallback.

External provider results and generated addresses remain unverified.
MX records indicate domain-level mail routing, not mailbox ownership.
"""

import re

import dns.exception
import dns.resolver
import requests

from config import settings
from intelligence.hr_contact_manager import register_contact, validate_email


DOMAIN_PATTERN = re.compile(
    r"^(?=.{1,253}$)"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}$"
)

HR_PREFIXES = ("careers", "jobs", "hr", "recruitment", "talent")
HR_KEYWORDS = (
    "human resources", "human resource", "recruit",
    "talent acquisition", "talent", "people operations",
    "people partner", "hr ", "hr-", "hr/", "staffing",
)


def normalize_domain(domain):
    """Normalize and validate a bare company domain."""
    if not isinstance(domain, str):
        return None

    value = domain.strip().lower()

    if "://" in value or "/" in value or ":" in value:
        return None

    value = value.rstrip(".")
    return value if DOMAIN_PATTERN.fullmatch(value) else None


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
        records = sorted(str(answer.exchange).rstrip(".") for answer in answers)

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

    if not isinstance(company, str) or not company.strip():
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


def _is_hr_candidate(email_record):
    """Keep addresses with HR-related public metadata or role prefixes."""
    email = email_record.get("value", "")
    local_part = email.split("@", 1)[0].lower() if "@" in email else ""

    if local_part in HR_PREFIXES:
        return True

    metadata = " ".join(
        str(email_record.get(field) or "")
        for field in ("department", "position", "seniority")
    ).lower()

    return any(keyword in metadata for keyword in HR_KEYWORDS)


def search_hunter_domain(domain, company=None, session=None):
    """Retrieve HR-related candidates from Hunter Domain Search.

    This function never marks returned addresses as verified.
    It returns a safe error result when credentials or the provider fail.
    """
    normalized = normalize_domain(domain)
    if not normalized:
        return {"success": False, "reason": "Invalid domain.", "candidates": []}

    api_key = getattr(settings, "HUNTER_API_KEY", "").strip()
    if not api_key:
        return {
            "success": False,
            "reason": "Hunter API key is not configured.",
            "candidates": [],
        }

    timeout = getattr(settings, "HUNTER_API_TIMEOUT_SECONDS", 10)
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        timeout = 10

    client = session or requests
    try:
        response = client.get(
            "https://api.hunter.io/v2/domain-search",
            params={"domain": normalized, "limit": 100},
            headers={"X-API-KEY": api_key},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Unexpected Hunter response format.")

        data = payload.get("data")
        if not isinstance(data, dict):
            raise ValueError("Hunter response did not contain valid data.")

        emails = data.get("emails", [])
        if not isinstance(emails, list):
            raise ValueError("Hunter email results were not a list.")

        candidates = []
        seen = set()

        for item in emails:
            if not isinstance(item, dict) or not _is_hr_candidate(item):
                continue

            email = item.get("value", "")
            if not validate_email(email):
                continue

            email = email.strip().lower()
            if email.rsplit("@", 1)[-1] != normalized or email in seen:
                continue

            seen.add(email)
            sources = item.get("sources") or []
            source_domains = sorted({
                str(source.get("domain", "")).strip()
                for source in sources
                if isinstance(source, dict) and source.get("domain")
            })

            candidates.append({
                "email": email,
                "position": item.get("position"),
                "department": item.get("department"),
                "provenance": item.get("provenance", "unknown"),
                "confidence": item.get("confidence"),
                "source_domains": source_domains[:10],
                "provider": "Hunter Domain Search",
                "verified": False,
            })

        return {
            "success": True,
            "provider": "hunter",
            "domain": normalized,
            "candidates": candidates,
            "verified": False,
        }

    except requests.RequestException as exc:
        return {
            "success": False,
            "reason": f"Hunter request failed: {type(exc).__name__}",
            "candidates": [],
        }
    except (ValueError, TypeError, KeyError) as exc:
        return {
            "success": False,
            "reason": f"Hunter response error: {type(exc).__name__}",
            "candidates": [],
        }


def discover_hr_candidates(company, domain, resolver=None, user_id=None):
    """Discover HR candidates, then fall back to generic patterns.

    Every candidate remains unverified until independently confirmed.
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

    hunter_result = search_hunter_domain(domain, company=company)
    candidates = hunter_result.get("candidates", [])
    discovery_method = "hunter"

    if not hunter_result["success"] or not candidates:
        discovery_method = "pattern_fallback"
        candidates = [
            {
                "email": email,
                "provider": "generated_pattern",
                "provenance": "generated",
                "verified": False,
            }
            for email in generated["candidates"]
        ]

    registered = []
    for candidate in candidates:
        email = candidate["email"]
        provenance = candidate.get("provenance", "unknown")
        source_domains = ", ".join(candidate.get("source_domains", []))
        source = (
            f"{candidate.get('provider', discovery_method)}; "
            f"provenance: {provenance}; "
            f"MX status: {mx_result['status']}; "
            f"public source domains: {source_domains or 'not supplied'}; "
            "not independently verified"
        )

        result = register_contact(
            email=email,
            company=company.strip(),
            name=None,
            role=candidate.get("position") or "Potential HR contact",
            source=source,
            user_id=user_id,
        )

        registered.append({
            "email": email,
            "registered": result["success"],
            "contact_id": result.get("contact_id"),
            "verified": False,
            "provider": candidate.get("provider"),
            "provenance": provenance,
            "confidence": candidate.get("confidence"),
            "reason": result.get("reason"),
        })

    return {
        "success": True,
        "company": company.strip(),
        "domain": generated["domain"],
        "mx_check": mx_result,
        "discovery_method": discovery_method,
        "provider_error": hunter_result.get("reason"),
        "candidates_generated": len(candidates),
        "registered": registered,
        "warning": (
            "All discovered and generated candidates remain unverified. "
            "MX records do not confirm individual mailbox existence or HR ownership."
        ),
    }
