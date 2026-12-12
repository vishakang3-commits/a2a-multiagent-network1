"""
Google Gemini AI Underwriting Analyst & Hybrid Document Extraction Engine.
Combines real generative AI reasoning (google-genai) with strict deterministic
security guardrails:
1. Semantic embeddings for Qdrant underwriting policy retrieval.
2. Fallback structured JSON extraction for messy/unstructured PDF & OCR text
   (all extracted fields remain subject to strict regex/date/account validation).
3. LangGraph AI Underwriting Analyst node providing semantic identity comparison,
   financial coherence reasoning, subtle risk signal detection, and an executive
   credit memo — conservatively bounded so AI can never override hard rejections
   or waive required human review when live institutional APIs are unavailable.
"""

import asyncio
import json
import os
import re
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

load_dotenv()

_EMBED_CACHE: Dict[str, List[float]] = {}

_GEMINI_PLACEHOLDERS = {
    "your_gemini_api_key",
    "your_api_key",
    "changeme",
    "none",
    "null",
}


def get_gemini_api_key() -> str:
    load_dotenv(override=True)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key.lower() in _GEMINI_PLACEHOLDERS:
        return ""
    return key


def get_gemini_model() -> str:
    load_dotenv(override=True)
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"


def get_gemini_embed_model() -> str:
    load_dotenv(override=True)
    return os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001").strip() or "gemini-embedding-001"


def is_gemini_configured() -> bool:
    return bool(get_gemini_api_key())


def get_gemini_status() -> Dict[str, Any]:
    key = get_gemini_api_key()
    masked = ""
    if key:
        masked = ("*" * len(key)) if len(key) <= 8 else f"{key[:4]}...{key[-4:]}"
    return {
        "ai_provider": "Google Gemini" if key else "Deterministic Rules (Gemini Key Not Set)",
        "ai_configured": bool(key),
        "ai_model": get_gemini_model(),
        "ai_embed_model": get_gemini_embed_model(),
        "gemini_key_masked": masked,
    }


def _get_client():
    key = get_gemini_api_key()
    if not key:
        return None
    from google import genai
    return genai.Client(api_key=key)


def _strip_json_fences(raw_text: str) -> str:
    txt = (raw_text or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def embed_text_gemini(text: str) -> Optional[List[float]]:
    """
    Computes a semantic embedding vector via Google Gemini Embeddings API.
    Returns None cleanly if GEMINI_API_KEY is unset or the call fails so callers
    can fall back to deterministic local embeddings.
    """
    cache_key = text[:512]
    if cache_key in _EMBED_CACHE:
        return _EMBED_CACHE[cache_key]

    client = _get_client()
    if not client:
        return None

    try:
        resp = client.models.embed_content(
            model=get_gemini_embed_model(),
            contents=text[:4000],
        )
        embeddings = getattr(resp, "embeddings", None) or []
        if embeddings and getattr(embeddings[0], "values", None):
            vec = [float(x) for x in embeddings[0].values]
            _EMBED_CACHE[cache_key] = vec
            return vec
    except Exception:
        return None
    return None


def extract_missing_document_fields_with_gemini(
    raw_text: str,
    doc_kind: str,
    missing_fields: List[str],
) -> Dict[str, Any]:
    """
    Uses Gemini structured JSON mode as a hybrid fallback when regex parsers miss
    fields in messy/unstructured OCR or PDF text. Never invents data (null if absent).
    """
    if not raw_text or not raw_text.strip() or not missing_fields:
        return {}
    client = _get_client()
    if not client:
        return {}

    from google.genai import types

    schema_hints = {
        "msme_certificate": {
            "udyam_number": "string matching UDYAM-XX-00-0000000 or null",
            "legal_name": "enterprise/business legal name or null",
            "enterprise_type": "MICRO, SMALL, MEDIUM, or null",
            "major_activity": "MANUFACTURING, SERVICES, TRADING, or null",
            "date_of_incorporation": "date string or null",
        },
        "bank_statement": {
            "bank_name": "bank institution name or null",
            "account_number": "bank account number string or null",
            "account_holder_name": "account holder legal name or null",
            "verified_bank_total_credits": "numeric total credits/deposits in INR or null",
            "verified_bank_total_debits": "numeric total debits/withdrawals in INR or null",
            "inward_cheque_bounces": "integer count or null",
            "operating_cash_flow": "POSITIVE or NEGATIVE or null",
        },
        "bank_confirmation_letter": {
            "authority": "issuing bank or branch name or null",
            "account_holder_name": "account holder / business name or null",
            "bank_name": "bank name or null",
            "bank_account_number": "account number confirmed in letter or null",
            "issue_date": "YYYY-MM-DD issue date or null",
            "valid_until": "YYYY-MM-DD expiry/valid-until date (or compute from 'valid for next N days' if issue_date is explicit) or null",
        },
    }

    prompt = (
        f"You are extracting structured verification fields from an Indian commercial loan document ({doc_kind}).\n"
        f"Regex extraction missed these fields: {', '.join(missing_fields)}.\n"
        f"Extract ONLY values explicitly present in the document text below. If a field is not stated, return null. Never fabricate numbers or dates.\n"
        f"Return strict JSON matching this shape: {json.dumps(schema_hints.get(doc_kind, {}))}\n\n"
        f"DOCUMENT TEXT:\n{raw_text[:8000]}"
    )

    try:
        candidates = list(dict.fromkeys([get_gemini_model(), "gemini-3.5-flash-lite", "gemini-flash-latest"]))
        resp = None
        for m in candidates:
            try:
                resp = client.models.generate_content(
                    model=m,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                        response_mime_type="application/json",
                    ),
                )
                break
            except Exception as inner_e:
                if "NOT_FOUND" in str(inner_e) or "404" in str(inner_e):
                    continue
                raise
        parsed = json.loads(_strip_json_fences(getattr(resp, "text", "") or "{}")) if resp else {}
        if isinstance(parsed, dict):
            return {k: v for k, v in parsed.items() if v is not None and str(v).strip() != ""}
    except Exception:
        return {}
    return {}


def _run_gemini_underwriting_sync(payload: Dict[str, Any]) -> Dict[str, Any]:
    model_name = get_gemini_model()
    client = _get_client()
    if not client:
        return {
            "ai_status": "UNAVAILABLE",
            "ai_provider": "Google Gemini",
            "model_name": model_name,
            "semantic_identity_assessment": {
                "same_legal_entity": None,
                "reasoning": "GEMINI_API_KEY is not configured in .env or API Settings; deterministic rule engine ran alone.",
            },
            "financial_coherence_assessment": {
                "coherent": None,
                "reasoning": "Awaiting GEMINI_API_KEY for narrative financial reasoning.",
            },
            "subtle_risk_signals": [],
            "recommended_officer_actions": [],
            "ai_risk_delta": 0.0,
            "executive_credit_memo": "Gemini AI Analyst unavailable (GEMINI_API_KEY not configured). Verification relied strictly on deterministic cross-agent rules.",
        }

    from google.genai import types

    prompt = (
        "You are a Senior Commercial Loan Underwriting AI Analyst inside a multi-agent A2A verification network.\n"
        "Review the verified evidence below from 4 independent sources (Consent/GSTIN Port 8001, MSME Udyam Port 8002, Banking PDF Port 8003, and 4-Day Bank Confirmation Letter Portal 4) plus deterministic policy checks.\n"
        "STRICT RULES:\n"
        "- Never invent figures, transactions, or registration numbers not shown in the input.\n"
        "- Note any subtle semantic discrepancies (e.g., entity naming variations, suspiciously high non-revenue inflows, borderline 4-day confirmation issues, tampering metadata, missing live API coverage).\n"
        "- Return `ai_risk_delta` between 0 and 15 (0 if consistent with rule findings, higher if you spot additional subtle risk).\n"
        "- Respond ONLY in strict JSON with keys:\n"
        "  {\n"
        '    "semantic_identity_assessment": {"same_legal_entity": true/false/null, "reasoning": "..."},\n'
        '    "financial_coherence_assessment": {"coherent": true/false/null, "reasoning": "..."},\n'
        '    "subtle_risk_signals": ["..."],\n'
        '    "recommended_officer_actions": ["..."],\n'
        '    "ai_risk_delta": 0,\n'
        '    "executive_credit_memo": "2-3 concise sentences summarizing credit readiness and verification limits."\n'
        "  }\n\n"
        f"VERIFIED EVIDENCE JSON:\n{json.dumps(payload, default=str)[:12000]}"
    )

    try:
        candidates = list(dict.fromkeys([model_name, "gemini-3.5-flash-lite", "gemini-flash-latest"]))
        resp = None
        used_model = model_name
        last_err = None
        for m in candidates:
            try:
                resp = client.models.generate_content(
                    model=m,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.1,
                        max_output_tokens=750,
                        response_mime_type="application/json",
                    ),
                )
                used_model = m
                break
            except Exception as inner_e:
                last_err = inner_e
                if "NOT_FOUND" in str(inner_e) or "404" in str(inner_e):
                    continue
                raise
        if resp is None:
            raise last_err or RuntimeError("No Gemini model succeeded")
        raw = json.loads(_strip_json_fences(getattr(resp, "text", "") or "{}"))
        if not isinstance(raw, dict):
            raise ValueError("Non-object JSON response from Gemini")

        raw_delta = float(raw.get("ai_risk_delta") or 0.0)
        bounded_delta = max(0.0, min(15.0, round(raw_delta, 1)))

        sem_id = raw.get("semantic_identity_assessment")
        if not isinstance(sem_id, dict):
            sem_id = {"same_legal_entity": None, "reasoning": "Not assessed"}

        fin_coh = raw.get("financial_coherence_assessment")
        if not isinstance(fin_coh, dict):
            fin_coh = {"coherent": None, "reasoning": "Not assessed"}

        signals = [str(s).strip() for s in (raw.get("subtle_risk_signals") or []) if str(s).strip()][:5]
        actions = [str(a).strip() for a in (raw.get("recommended_officer_actions") or []) if str(a).strip()][:5]
        memo = str(raw.get("executive_credit_memo") or "").strip() or "Gemini AI completed structured underwriting review."

        return {
            "ai_status": "AI_ANALYZED",
            "ai_provider": "Google Gemini",
            "model_name": used_model,
            "semantic_identity_assessment": {
                "same_legal_entity": sem_id.get("same_legal_entity"),
                "reasoning": str(sem_id.get("reasoning") or ""),
            },
            "financial_coherence_assessment": {
                "coherent": fin_coh.get("coherent"),
                "reasoning": str(fin_coh.get("reasoning") or ""),
            },
            "subtle_risk_signals": signals,
            "recommended_officer_actions": actions,
            "ai_risk_delta": bounded_delta,
            "executive_credit_memo": memo,
        }
    except Exception as exc:
        return {
            "ai_status": "UNAVAILABLE",
            "ai_provider": "Google Gemini",
            "model_name": model_name,
            "semantic_identity_assessment": {
                "same_legal_entity": None,
                "reasoning": f"Gemini AI call failed safely ({type(exc).__name__}); deterministic rule results preserved.",
            },
            "financial_coherence_assessment": {
                "coherent": None,
                "reasoning": "Unavailable due to AI provider error.",
            },
            "subtle_risk_signals": [],
            "recommended_officer_actions": ["Complete manual underwriter review due to AI service unavailability."],
            "ai_risk_delta": 0.0,
            "executive_credit_memo": f"Gemini AI Analyst encountered an error ({type(exc).__name__}); deterministic verification score and mismatches remain authoritative.",
        }


async def run_gemini_underwriting_analysis(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Async non-blocking Gemini AI Underwriting Analyst call with 35s timeout."""
    try:
        return await asyncio.wait_for(asyncio.to_thread(_run_gemini_underwriting_sync, payload), timeout=35.0)
    except asyncio.TimeoutError:
        return {
            "ai_status": "UNAVAILABLE",
            "ai_provider": "Google Gemini",
            "model_name": get_gemini_model(),
            "semantic_identity_assessment": {
                "same_legal_entity": None,
                "reasoning": "Gemini AI request timed out after 35s; deterministic rules preserved.",
            },
            "financial_coherence_assessment": {
                "coherent": None,
                "reasoning": "Timed out awaiting AI response.",
            },
            "subtle_risk_signals": [],
            "recommended_officer_actions": ["Review deterministic cross-agent results manually."],
            "ai_risk_delta": 0.0,
            "executive_credit_memo": "Gemini AI Analyst timed out; deterministic rule engine evaluation remains intact.",
        }
