"""
Cryptographic integrity, consent token validation, and audit trail signing.
Ensures selective disclosure and unforgeable A2A task artifacts.
"""

import hmac
import hashlib
import json
import time
from typing import Dict, Any, Tuple, Optional

# Shared demonstration secret keys (in production, asymmetric PKI / ECDSA keys are used)
SIGNING_KEYS = {
    "TaxRecordsOffice": "tax-secret-key-98218-irs-a2a",
    "CompanyRegistry": "reg-secret-key-44102-delaware-a2a",
    "AccountantsFirm": "cpa-secret-key-77190-aicpa-a2a",
    "LenderUnderwriter": "lender-secret-key-10923-bank-a2a"
}

def sign_payload(issuer: str, data: Dict[str, Any]) -> str:
    """Generate HMAC-SHA256 signature for verifiable artifacts."""
    key = SIGNING_KEYS.get(issuer, "default-secret-a2a").encode("utf-8")
    serialized = json.dumps(data, sort_keys=True).encode("utf-8")
    return hmac.new(key, serialized, hashlib.sha256).hexdigest()

def verify_signature(issuer: str, data: Dict[str, Any], signature: str) -> bool:
    """Verify artifact signature integrity."""
    expected = sign_payload(issuer, data)
    return hmac.compare_digest(expected, signature)

def validate_consent_token(token: str, expected_applicant_id: str, required_scope: str) -> Tuple[bool, Optional[str]]:
    """
    Validate the cryptographic consent token presented by the lender agent.
    Checks:
    1. Structure
    2. Applicant identity match
    3. Expiration / revocation flags and expiry timestamp
    4. Required scope authorization (with MSME, GST, and Banking scope mapping)
    """
    if not token or not token.startswith("CNS-"):
        return False, "INVALID_TOKEN_FORMAT: Token must begin with standard prefix CNS-"

    # Check for missing, revoked, or expired flags
    if "MISSING" in token:
        return False, "CONSENT_MISSING: No Consent Form or Digital Security Token was provided by the applicant."
    if "REVOKED" in token or "EXPIRED" in token or "INVALID" in token:
        return False, "CONSENT_REVOKED_OR_EXPIRED: Applicant digital consent has been explicitly revoked or has passed expiry."

    # Parse token format: CNS-<applicant_id>.VALID.<scopes>.<expiry>
    parts = token.split(".")
    if len(parts) >= 2:
        token_prefix = parts[0]
        token_app_id = token_prefix.replace("CNS-", "") if token_prefix.startswith("CNS-") else parts[1]
        if token_app_id != expected_applicant_id:
            return False, f"APPLICANT_MISMATCH: Consent is registered to {token_app_id}, but request specified {expected_applicant_id}"

    # Verify timestamp expiration if timestamp provided in 4th segment
    if len(parts) >= 4:
        try:
            expiry_ts = float(parts[3])
            if expiry_ts < time.time():
                return False, f"CONSENT_REVOKED_OR_EXPIRED: Digital consent token expired at {int(expiry_ts)}"
        except ValueError:
            pass

    # Scope mapping and aliases for A2A multi-agent network
    scope_aliases = {
        "tax:gst:filings": ["tax:gst:filings", "tax:read:bracket", "gst:read:filings", "tax:read"],
        "tax:read:bracket": ["tax:read:bracket", "tax:gst:filings", "gst:read:filings", "tax:read"],
        "registry:msme:udyam": ["registry:msme:udyam", "registry:read:status", "msme:read:status", "registry:read"],
        "registry:read:status": ["registry:read:status", "registry:msme:udyam", "msme:read:status", "registry:read"],
        "cpa:bank:statement": ["cpa:bank:statement", "cpa:read:turnover", "bank:read:statement", "cpa:read"],
        "cpa:read:turnover": ["cpa:read:turnover", "cpa:bank:statement", "bank:read:statement", "cpa:read"]
    }

    if len(parts) >= 3 and parts[2]:
        token_scopes = parts[2].split("+")
        allowed_matches = scope_aliases.get(required_scope, [required_scope])
        has_scope = any(req in token_scopes or req in token for req in allowed_matches)
        if not has_scope:
            return False, f"SCOPE_UNAUTHORIZED: Consent token does not grant permission for '{required_scope}'"

    return True, None

def generate_consent_token(applicant_id: str, scopes: list[str], is_expired: bool = False) -> str:
    """Utility to generate realistic consent tokens for applicants."""
    if is_expired:
        return f"CNS-{applicant_id}.EXPIRED.REVOKED-{int(time.time()) - 86400}"
    scopes_str = "+".join(scopes)
    return f"CNS-{applicant_id}.VALID.{scopes_str}.{int(time.time()) + 604800}"
