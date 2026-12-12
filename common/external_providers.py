"""
External Institutional API Integrations for Stage 1 (Sandbox) & Stage 2 (Production):
1. MSME Udyam Verification via Surepass API (or authorized KYB endpoint)
2. GSTIN Verification via Sandbox.co.in API (or authorized GSP endpoint)

Loads credentials from `.env` or environment variables. When API credentials
are not configured yet, returns structured status so agents seamlessly fall back
to borrower-submitted document verification without crashing.
"""

import os
import re
import time
from typing import Any, Dict, Optional
import httpx
from dotenv import load_dotenv
from common.ai_underwriter import get_gemini_status, _GEMINI_PLACEHOLDERS

GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

load_dotenv()

# Cached Sandbox auth token
_SANDBOX_TOKEN_CACHE: Dict[str, Any] = {"token": None, "expires_at": 0.0}


_PLACEHOLDER_VALUES = {
    "your_surepass_sandbox_token",
    "your_sandbox_api_key",
    "your_sandbox_api_secret",
    "changeme",
    "none",
    "null",
}


def _clean_secret(env_name: str) -> str:
    val = os.getenv(env_name, "").strip()
    if val.lower() in _PLACEHOLDER_VALUES:
        return ""
    return val


def _mask_secret(val: str) -> str:
    v = (val or "").strip()
    if not v:
        return ""
    if len(v) <= 8:
        return "*" * len(v)
    return f"{v[:4]}...{v[-4:]}"


def apply_runtime_config(
    surepass_token: Optional[str] = None,
    surepass_base_url: Optional[str] = None,
    sandbox_api_key: Optional[str] = None,
    sandbox_api_secret: Optional[str] = None,
    sandbox_base_url: Optional[str] = None,
    gemini_api_key: Optional[str] = None,
    gemini_model: Optional[str] = None,
    persist_to_env_file: bool = False,
) -> Dict[str, Any]:
    """Updates environment variables in memory (and optionally persists to .env)."""
    if surepass_base_url is not None and surepass_base_url.strip():
        os.environ["SUREPASS_BASE_URL"] = surepass_base_url.strip()
    if surepass_token is not None:
        os.environ["SUREPASS_API_TOKEN"] = surepass_token.strip()
    if sandbox_base_url is not None and sandbox_base_url.strip():
        os.environ["SANDBOX_BASE_URL"] = sandbox_base_url.strip()
    if sandbox_api_key is not None:
        os.environ["SANDBOX_API_KEY"] = sandbox_api_key.strip()
    if sandbox_api_secret is not None:
        os.environ["SANDBOX_API_SECRET"] = sandbox_api_secret.strip()
        _SANDBOX_TOKEN_CACHE["token"] = None
        _SANDBOX_TOKEN_CACHE["expires_at"] = 0.0
    if gemini_api_key is not None:
        os.environ["GEMINI_API_KEY"] = gemini_api_key.strip()
    if gemini_model is not None and gemini_model.strip():
        os.environ["GEMINI_MODEL"] = gemini_model.strip()

    if persist_to_env_file:
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env_path = os.path.join(root_dir, ".env")
        lines = [
            "# Auto-updated via Loan Verification Portal API Settings",
            f"SUREPASS_BASE_URL={os.getenv('SUREPASS_BASE_URL', 'https://kyc-api.surepass.io')}",
            f"SUREPASS_API_TOKEN={os.getenv('SUREPASS_API_TOKEN', '')}",
            f"SANDBOX_BASE_URL={os.getenv('SANDBOX_BASE_URL', 'https://test-api.sandbox.co.in')}",
            f"SANDBOX_API_KEY={os.getenv('SANDBOX_API_KEY', '')}",
            f"SANDBOX_API_SECRET={os.getenv('SANDBOX_API_SECRET', '')}",
            f"GEMINI_API_KEY={os.getenv('GEMINI_API_KEY', '')}",
            f"GEMINI_MODEL={os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')}",
            "",
        ]
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    return get_integration_status()


def get_integration_status() -> Dict[str, Any]:
    """Reports which external Stage 1/Stage 2 APIs and AI models have credentials configured."""
    load_dotenv(override=True)
    sp_tok = _clean_secret("SUREPASS_API_TOKEN")
    sb_key = _clean_secret("SANDBOX_API_KEY")
    sb_sec = _clean_secret("SANDBOX_API_SECRET")
    surepass_ok = bool(sp_tok)
    sandbox_ok = bool(sb_key and sb_sec)
    ai_st = get_gemini_status()
    return {
        "msme_provider": "Surepass Udyam API" if surepass_ok else "Document Extraction (Local)",
        "msme_live_configured": surepass_ok,
        "msme_base_url": os.getenv("SUREPASS_BASE_URL", "https://kyc-api.surepass.io").strip(),
        "surepass_token_masked": _mask_secret(sp_tok),
        "gst_provider": "Sandbox.co.in GSTIN API" if sandbox_ok else "Document Extraction (Local)",
        "gst_live_configured": sandbox_ok,
        "gst_base_url": os.getenv("SANDBOX_BASE_URL", "https://test-api.sandbox.co.in").strip(),
        "sandbox_key_masked": _mask_secret(sb_key),
        "banking_provider": "Borrower PDF Statement Extraction (Stage 1)",
        **ai_st,
    }


async def verify_udyam_via_surepass(udyam_number: str) -> Dict[str, Any]:
    """
    Calls Surepass Udyam Verification API (`POST /api/v1/corporate/udyam-verification`).
    Returns standardized verification result with `live_verified=True` on success.
    """
    load_dotenv(override=True)
    token = _clean_secret("SUREPASS_API_TOKEN")
    base_url = os.getenv("SUREPASS_BASE_URL", "https://kyc-api.surepass.io").strip().rstrip("/")

    if not token:
        return {
            "live_verified": False,
            "api_configured": False,
            "source": "BORROWER_DOCUMENT_EXTRACTION",
            "reason": "SUREPASS_API_TOKEN not configured in environment (.env)",
        }

    url = f"{base_url}/api/v1/corporate/udyam-verification"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {"id_number": udyam_number.strip().upper()}

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}

        if resp.status_code == 200 and body.get("success", True):
            data = body.get("data") or {}
            main_details = data.get("main_details") or data
            enterprise_name = (
                main_details.get("name_of_enterprise")
                or main_details.get("enterprise_name")
                or data.get("enterprise_name")
                or data.get("legal_name")
                or ""
            )
            ent_type = (
                main_details.get("enterprise_type")
                or main_details.get("organization_type")
                or data.get("enterprise_type")
                or "SMALL"
            )
            major_act = (
                main_details.get("major_activity")
                or data.get("major_activity")
                or "MANUFACTURING"
            )
            state_name = (
                (data.get("official_address") or {}).get("state")
                or main_details.get("state")
                or "India"
            )
            incorp_date = (
                main_details.get("date_of_incorporation")
                or main_details.get("date_of_commencement")
                or "2020-01-01"
            )
            raw_status = str(main_details.get("status") or data.get("status") or "ACTIVE").upper()
            is_suspended = any(w in raw_status for w in ["SUSPENDED", "CANCELLED", "INACTIVE", "DEREGISTERED"])

            return {
                "live_verified": True,
                "api_configured": True,
                "source": "SUREPASS_UDYAM_API",
                "record": {
                    "udyam_number": udyam_number.strip().upper(),
                    "legal_name": enterprise_name,
                    "enterprise_type": str(ent_type).upper(),
                    "major_activity": str(major_act).upper(),
                    "state_jurisdiction": state_name,
                    "date_of_incorporation": incorp_date,
                    "status": "SUSPENDED" if is_suspended else "ACTIVE",
                    "standing": "DEREGISTERED_DELINQUENT" if is_suspended else "GOOD_STANDING",
                    "valid_udyam_format": True,
                },
                "raw_status_code": resp.status_code,
            }

        msg = body.get("message") or body.get("detail") or f"HTTP {resp.status_code}"
        return {
            "live_verified": False,
            "api_configured": True,
            "source": "SUREPASS_API_ERROR",
            "not_found": resp.status_code in (404, 422),
            "error": msg,
            "raw_status_code": resp.status_code,
        }
    except Exception as exc:
        return {
            "live_verified": False,
            "api_configured": True,
            "source": "SUREPASS_API_UNREACHABLE",
            "error": str(exc),
        }


async def _get_sandbox_access_token(base_url: str, api_key: str, api_secret: str) -> Optional[str]:
    """Authenticates with Sandbox.co.in `/authenticate` and caches the JWT briefly."""
    now = time.time()
    if _SANDBOX_TOKEN_CACHE["token"] and now < _SANDBOX_TOKEN_CACHE["expires_at"]:
        return _SANDBOX_TOKEN_CACHE["token"]

    auth_url = f"{base_url}/authenticate"
    headers = {
        "x-api-key": api_key,
        "x-api-secret": api_secret,
        "x-api-version": "1.0",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(auth_url, headers=headers)
        if resp.status_code == 200:
            data = resp.json()
            token = data.get("access_token") or (data.get("data") or {}).get("access_token")
            if token:
                _SANDBOX_TOKEN_CACHE["token"] = token
                _SANDBOX_TOKEN_CACHE["expires_at"] = now + 1800  # 30 mins cache
                return token
    return None


async def verify_gstin_via_sandbox(gstin: str) -> Dict[str, Any]:
    """
    Calls Sandbox.co.in GSTIN Verification API (`POST /gst/compliance/public/gstin/verify` or `/search`).
    Returns standardized taxpayer legal name, status, and registration info.
    Explicitly marks that GSTR-1 / GSTR-3B / turnover are NOT returned by basic GSTIN verification.
    """
    load_dotenv(override=True)
    clean_gstin = (gstin or "").strip().upper()
    if not clean_gstin or not GSTIN_REGEX.match(clean_gstin):
        return {
            "live_verified": False,
            "api_configured": True,
            "verification_status": "FAILED",
            "source": "GSTIN_FORMAT_VALIDATION",
            "error": f"INVALID_GSTIN_FORMAT: '{clean_gstin or 'empty'}' does not match the 15-character Indian GSTIN format.",
            "gstr1_gstr3b_verified": False,
            "turnover_verified": False,
        }

    api_key = _clean_secret("SANDBOX_API_KEY")
    api_secret = _clean_secret("SANDBOX_API_SECRET")
    configured_base_url = os.getenv("SANDBOX_BASE_URL", "https://test-api.sandbox.co.in").strip().rstrip("/")
    base_url = configured_base_url
    if api_key.startswith("key_live_") and "test-api.sandbox.co.in" in base_url:
        base_url = "https://api.sandbox.co.in"

    is_prod_mode = (
        os.getenv("GST_LIVE_PRODUCTION", "false").strip().lower() == "true"
        and "test-api" not in base_url
        and api_key.startswith("key_live_")
    )

    if not api_key or not api_secret:
        return {
            "live_verified": False,
            "api_configured": False,
            "verification_status": "UNAVAILABLE",
            "source": "SANDBOX_CREDENTIALS_MISSING",
            "reason": "SANDBOX_API_KEY / SANDBOX_API_SECRET not configured in environment (.env)",
            "gstr1_gstr3b_verified": False,
            "turnover_verified": False,
        }

    try:
        access_token = await _get_sandbox_access_token(base_url, api_key, api_secret)
        if not access_token:
            return {
                "live_verified": False,
                "api_configured": True,
                "verification_status": "UNAVAILABLE",
                "source": "SANDBOX_AUTH_FAILED",
                "error": "Failed to authenticate with Sandbox.co.in API",
                "gstr1_gstr3b_verified": False,
                "turnover_verified": False,
            }

        headers = {
            "Content-Type": "application/json",
            "authorization": access_token,
            "x-api-key": api_key,
            "x-api-version": "1.0.0",
        }
        resp = None
        body = {}
        async with httpx.AsyncClient(timeout=12.0) as client:
            for endpoint in ["/gst/compliance/public/gstin/verify", "/gst/compliance/public/gstin/search"]:
                resp = await client.post(f"{base_url}{endpoint}", json={"gstin": clean_gstin}, headers=headers)
                body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                if resp.status_code == 200:
                    break

        if resp is not None and resp.status_code == 200:
            outer = body.get("data") or {}
            inner = outer.get("data") if isinstance(outer.get("data"), dict) else outer
            legal_name = (inner.get("legalName") or inner.get("lgnm") or "").strip()
            trade_name = (inner.get("tradeNam") or inner.get("tradeName") or "").strip()
            raw_status = str(inner.get("status") or inner.get("sts") or "").strip()
            valid_gstin = bool(inner.get("validGstin", bool(legal_name or trade_name)))
            state_name = (inner.get("stateName") or "").strip()
            state_code = str(inner.get("stateCode") or clean_gstin[:2]).strip()
            pan = (inner.get("pan") or clean_gstin[2:12]).strip()
            reg_start_date = (inner.get("regStartDate") or inner.get("rgdt") or "").strip()
            business_nature = (inner.get("bussNature") or inner.get("ctb") or "").strip()

            status_upper = raw_status.upper()
            is_inactive = any(w in status_upper for w in ["CANCEL", "SUSPEND", "INACTIVE"])
            if not valid_gstin:
                ver_status = "FAILED"
                gst_status_norm = "INVALID_OR_UNREGISTERED"
            elif is_inactive:
                ver_status = "FAILED"
                gst_status_norm = status_upper
            else:
                ver_status = "LIVE_VERIFIED" if is_prod_mode else "SANDBOX_VERIFIED"
                gst_status_norm = "ACTIVE" if "ACTIVE" in status_upper or not status_upper else status_upper

            return {
                "live_verified": valid_gstin and not is_inactive,
                "api_configured": True,
                "verification_status": ver_status,
                "source": "SANDBOX_GSTIN_API",
                "record": {
                    "gstin": clean_gstin,
                    "legal_name": legal_name or trade_name,
                    "trade_name": trade_name,
                    "gst_registration_status": raw_status or gst_status_norm,
                    "gst_filing_status": gst_status_norm,
                    "state_name": state_name,
                    "state_code": state_code,
                    "pan": pan,
                    "reg_start_date": reg_start_date,
                    "business_nature": business_nature,
                    "valid_gstin_format": True,
                    "valid_gstin_api": valid_gstin,
                    "gstr1_gstr3b_verified": False,
                    "turnover_verified": False,
                    "api_scope_note": "Basic GSTIN public registration check only. GSTR-1, GSTR-3B, and actual turnover are NOT verified by this API.",
                },
                "raw_status_code": resp.status_code,
            }

        status_cd = resp.status_code if resp is not None else 503
        msg = body.get("message") or f"HTTP {status_cd}"
        is_not_found = status_cd in (400, 404, 422)
        return {
            "live_verified": False,
            "api_configured": True,
            "verification_status": "FAILED" if is_not_found else "UNAVAILABLE",
            "source": "SANDBOX_GSTIN_API",
            "error": msg,
            "raw_status_code": status_cd,
            "gstr1_gstr3b_verified": False,
            "turnover_verified": False,
        }
    except httpx.TimeoutException:
        return {
            "live_verified": False,
            "api_configured": True,
            "verification_status": "UNAVAILABLE",
            "source": "SANDBOX_API_TIMEOUT",
            "error": "Sandbox.co.in GSTIN API request timed out.",
            "gstr1_gstr3b_verified": False,
            "turnover_verified": False,
        }
    except Exception as exc:
        return {
            "live_verified": False,
            "api_configured": True,
            "verification_status": "UNAVAILABLE",
            "source": "SANDBOX_API_UNREACHABLE",
            "error": str(exc),
            "gstr1_gstr3b_verified": False,
            "turnover_verified": False,
        }
