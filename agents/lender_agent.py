"""
Lender Underwriting Agent Service (Port 8000).
Acts as the central underwriting orchestrator and host for the Loan Officer Dashboard.
Coordinates LangGraph workflow over the A2A network and serves interactive UI.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import os
import time
import re
from typing import Dict, Any, List, Optional

import base64
from common.external_providers import get_integration_status, apply_runtime_config
from common.document_security import (
    analyze_msme_certificate,
    analyze_bank_statement_pdf,
    analyze_govt_confirmation_letter,
    validate_4_day_confirmation_window,
)
from common.document_parser import (
    extract_text_from_file_bytes,
    parse_consent_document,
    parse_msme_document,
    parse_bank_document,
    parse_currency_amount,
    build_dynamic_application,
)
from underwriting.workflow import run_underwriting_pipeline, policy_store
from underwriting.discovery import A2ADiscoveryRegistry
from underwriting.telemetry import GLOBAL_TRACER

app = FastAPI(title="Lender Underwriting & Loan Officer Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PORT = 8000
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")

# Audit log store for officer decisions and dynamic user applications
AUDIT_LOGS: List[Dict[str, Any]] = []
LATEST_RESULTS: Dict[str, Any] = {}
OFFICER_DECISIONS: Dict[str, Any] = {}
APPLICANTS_STORE: Dict[str, Dict[str, Any]] = {}

class Verify3PortalsJson(BaseModel):
    consent_content: str = ""
    msme_content: str = ""
    bank_content: str = ""
    confirmation_content: str = ""
    consent_is_fake: bool = False
    msme_is_fake: bool = False
    bank_is_fake: bool = False
    applicant_id: Optional[str] = None

class ManualLoanInputRequest(BaseModel):
    business_name: str
    applicant_id: Optional[str] = None
    consent_status: str = "VALID"
    consent_token: Optional[str] = None
    gstin: str = ""
    claimed_annual_revenue: Any = 0
    official_gst_sales: Optional[Any] = None
    msme_udyam_number: str = ""
    msme_enterprise_name: Optional[str] = None
    msme_enterprise_type: str = "SMALL"
    msme_major_activity: str = "MANUFACTURING"
    msme_status: str = "ACTIVE"
    bank_name: str = ""
    bank_account_number: str = ""
    bank_account_holder: Optional[str] = None
    bank_total_credits: Any = 0
    inward_cheque_bounces: int = 0
    operating_cash_flow: str = "POSITIVE"
    stated_operating_cashflow: str = "POSITIVE"
    confirmation_authority: Optional[str] = None
    confirmation_holder_name: Optional[str] = None
    confirmation_bank_account: Optional[str] = None
    confirmation_issue_date: Optional[str] = None
    confirmation_valid_until: Optional[str] = None

class OfficerDecisionRequest(BaseModel):
    applicant_id: str
    decision: str # "APPROVE" | "REJECT" | "REQUEST_MANUAL_AUDIT"
    officer_name: str
    notes: str
    business_name: Optional[str] = None

OFFICER_USERS = {
    "officer": {
        "username": "officer",
        "password": "password123",
        "full_name": "Senior Underwriter Sarah Chen",
        "role": "Loan Underwriting Officer"
    },
    "accountant": {
        "username": "accountant",
        "password": "password123",
        "full_name": "Senior Loan Accountant Marcus Vance",
        "role": "Loan Accountant / Auditor"
    },
    "admin": {
        "username": "admin",
        "password": "adminpassword",
        "full_name": "Chief Credit Officer",
        "role": "Credit Adjudication Manager"
    }
}

class LoginRequest(BaseModel):
    username: str
    password: str

class RegisterRequest(BaseModel):
    full_name: str
    email: str
    role: str = "Branch Credit Manager"
    password: str
    username: Optional[str] = None

class ConsentUploadJson(BaseModel):
    file_content: str
    filename: Optional[str] = "consent_letter.txt"
    applicant_id: Optional[str] = None

def parse_consent_letter_text(text: str) -> Dict[str, Any]:
    """Extracts applicant reference, MSME Udyam, GSTIN, bank details, and consent token from uploaded consent letter."""
    app_id_match = re.search(r"\b(APP-[A-Z0-9-]+)\b", text, re.IGNORECASE)
    app_id = app_id_match.group(1).upper() if app_id_match else None

    # 1. Digital Security Token
    token_match = re.search(r"(CNS-[A-Za-z0-9\-.:+_]+)", text)
    token = token_match.group(1) if token_match else None

    # 2. MSME Udyam Registration Number
    udyam_match = re.search(r"(UDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7})", text)
    udyam_number = udyam_match.group(1) if udyam_match else None

    # 3. GSTIN (15 character Indian GST Identification Number)
    gstin_match = re.search(r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1})\b", text)
    gstin = gstin_match.group(1) if gstin_match else None

    # 4. Bank Account Number
    bank_acc_match = re.search(r"\b([A-Z]{3,5}-[0-9]{8,14})\b", text)
    bank_account = bank_acc_match.group(1) if bank_acc_match else None

    return {
        "applicant_id": app_id,
        "token": token,
        "udyam_number": udyam_number,
        "gstin": gstin,
        "bank_account": bank_account
    }

async def process_consent_letter(text: str, filename: str = "consent_letter.txt", forced_applicant_id: Optional[str] = None):
    consent_info = parse_consent_document(text) if text.strip() else {}
    if forced_applicant_id and not consent_info.get("applicant_id"):
        consent_info["applicant_id"] = forced_applicant_id

    active_applicant = build_dynamic_application(
        consent_info=consent_info,
        msme_info={},
        bank_info={},
        has_consent_doc=bool(text.strip()),
        has_msme_doc=False,
        has_bank_doc=False,
    )
    app_id = active_applicant["id"]
    APPLICANTS_STORE[app_id] = active_applicant

    result = await run_underwriting_pipeline(active_applicant)
    LATEST_RESULTS[app_id] = result

    AUDIT_LOGS.append({
        "timestamp": time.time(),
        "type": "A2A_VERIFICATION_COMPLETED",
        "applicant_id": app_id,
        "business_name": active_applicant["business_name"],
        "recommendation": result["recommendation"],
        "risk_score": result["risk_score"],
        "mismatches_count": len(result["mismatches"]),
        "uploaded_filename": filename
    })

    return {
        "success": True,
        "applicant_id": app_id,
        "applicant": active_applicant,
        "filename": filename,
        "detected_token": consent_info.get("consent_token"),
        "detected_udyam": consent_info.get("msme_udyam_number"),
        "detected_gstin": consent_info.get("gstin"),
        "detected_bank_account": consent_info.get("bank_account_number"),
        "verification": result
    }

@app.post("/api/login")
async def login(req: LoginRequest):
    """Authenticate loan officer, manager, or accountant session."""
    u = req.username.strip().lower()
    user = OFFICER_USERS.get(u)
    if user:
        if user["password"] == req.password:
            return {
                "success": True,
                "user": {
                    "username": user["username"],
                    "email": user.get("email", f"{user['username']}@bank.internal"),
                    "full_name": user["full_name"],
                    "role": user["role"]
                },
                "token": f"sess-{user['username']}-{int(time.time())}"
            }
        else:
            raise HTTPException(status_code=401, detail="Incorrect password. For demo, try: password123")

    # Allow custom loan officer/manager names with any password
    if req.username.strip() and req.password.strip():
        clean_name = req.username.strip().replace(".", " ").replace("_", " ").title()
        is_mgr = "manager" in req.username.lower() or "mgr" in req.username.lower()
        role = "Branch Credit Manager" if is_mgr else "Loan Underwriting Staff"
        return {
            "success": True,
            "user": {
                "username": req.username.strip(),
                "email": f"{req.username.strip().lower()}@bank.internal",
                "full_name": f"{clean_name}",
                "role": role
            },
            "token": f"sess-{req.username.strip()}-{int(time.time())}"
        }
    raise HTTPException(status_code=400, detail="Username/Email and password are required")

@app.post("/api/register")
async def register(req: RegisterRequest):
    """Register a new bank manager or officer official account."""
    email_clean = req.email.strip().lower()
    if not email_clean or "@" not in email_clean:
        raise HTTPException(status_code=400, detail="A valid official bank email is required.")
    if not req.full_name.strip():
        raise HTTPException(status_code=400, detail="Full name is required.")
    if not req.password.strip():
        raise HTTPException(status_code=400, detail="Password is required.")

    username = req.username.strip().lower() if req.username else email_clean.split("@")[0]
    
    user_record = {
        "username": username,
        "email": email_clean,
        "password": req.password,
        "full_name": req.full_name.strip(),
        "role": req.role.strip() or "Branch Credit Manager"
    }
    OFFICER_USERS[username] = user_record
    OFFICER_USERS[email_clean] = user_record

    AUDIT_LOGS.append({
        "timestamp": time.time(),
        "type": "OFFICER_REGISTERED",
        "username": username,
        "email": email_clean,
        "full_name": user_record["full_name"],
        "role": user_record["role"]
    })

    return {
        "success": True,
        "message": "Account created successfully",
        "user": {
            "username": user_record["username"],
            "email": user_record["email"],
            "full_name": user_record["full_name"],
            "role": user_record["role"]
        },
        "token": f"sess-{username}-{int(time.time())}"
    }

@app.post("/api/logout")
async def logout():
    """Clear session on server side."""
    return {"success": True, "message": "Logged out successfully"}

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "LenderUnderwritingAgent", "port": PORT}

@app.get("/api/integrations-status")
async def integrations_status():
    """Returns Stage 1/2 external API integration status (Surepass MSME, Sandbox GSTIN, Banking PDF)."""
    return get_integration_status()

class IntegrationsConfigRequest(BaseModel):
    surepass_base_url: Optional[str] = None
    surepass_token: Optional[str] = None
    sandbox_base_url: Optional[str] = None
    sandbox_api_key: Optional[str] = None
    sandbox_api_secret: Optional[str] = None
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None

@app.post("/api/integrations-config")
async def update_integrations_config(req: IntegrationsConfigRequest):
    """Saves API & Gemini AI keys to .env and live-syncs Ports 8000-8003 immediately."""
    import httpx
    status = apply_runtime_config(
        surepass_token=req.surepass_token,
        surepass_base_url=req.surepass_base_url,
        sandbox_api_key=req.sandbox_api_key,
        sandbox_api_secret=req.sandbox_api_secret,
        sandbox_base_url=req.sandbox_base_url,
        gemini_api_key=req.gemini_api_key,
        gemini_model=req.gemini_model,
        persist_to_env_file=True,
    )
    if req.gemini_api_key is not None or req.gemini_model is not None:
        try:
            policy_store.refresh_embeddings()
        except Exception:
            pass
    payload = req.model_dump(exclude_none=True)
    async with httpx.AsyncClient(timeout=3.0) as client:
        for url in [
            "http://127.0.0.1:8001/internal/integrations",
            "http://127.0.0.1:8002/internal/integrations",
            "http://127.0.0.1:8003/internal/integrations",
        ]:
            try:
                await client.post(url, json=payload)
            except Exception:
                pass
    return {"success": True, "status": status}

@app.get("/api/applicants")
async def get_applicants():
    """Returns evaluated borrower applications stored in the active session."""
    results = []
    for app_id, app_data in APPLICANTS_STORE.items():
        clean = {k: v for k, v in app_data.items() if not k.endswith("_b64")}
        results.append({
            **clean,
            "has_run": app_id in LATEST_RESULTS,
            "last_recommendation": LATEST_RESULTS.get(app_id, {}).get("recommendation", "NOT_EVALUATED"),
            "risk_score": LATEST_RESULTS.get(app_id, {}).get("risk_score", None),
            "officer_decision": OFFICER_DECISIONS.get(app_id)
        })
    return results

@app.get("/api/applicants/{applicant_id}")
async def get_applicant(applicant_id: str):
    app_data = APPLICANTS_STORE.get(applicant_id)
    if not app_data:
        raise HTTPException(status_code=404, detail="Applicant not found")
    clean = {k: v for k, v in app_data.items() if not k.endswith("_b64")}
    return {
        "applicant": clean,
        "latest_verification": LATEST_RESULTS.get(applicant_id),
        "officer_decision": OFFICER_DECISIONS.get(applicant_id)
    }

@app.post("/api/verify/{applicant_id}")
async def trigger_verification(applicant_id: str):
    """Triggers verification for an existing dynamically uploaded applicant."""
    app_data = APPLICANTS_STORE.get(applicant_id)
    if not app_data:
        raise HTTPException(status_code=404, detail="Applicant not found")

    result = await run_underwriting_pipeline(app_data)
    LATEST_RESULTS[applicant_id] = result

    AUDIT_LOGS.append({
        "timestamp": time.time(),
        "type": "A2A_VERIFICATION_COMPLETED",
        "applicant_id": applicant_id,
        "business_name": app_data["business_name"],
        "recommendation": result["recommendation"],
        "risk_score": result["risk_score"],
        "mismatches_count": len(result["mismatches"])
    })

    return result

@app.post("/api/upload-consent")
async def upload_consent_file(file: UploadFile = File(...), applicant_id: Optional[str] = Form(None)):
    """Receives an uploaded borrower consent letter file (.pdf, .txt, .json) and executes multi-agent verification."""
    content_bytes = await file.read()
    text = extract_text_from_file_bytes(content_bytes, file.filename or "consent_letter.txt")
    return await process_consent_letter(text, filename=file.filename or "consent_letter.txt", forced_applicant_id=applicant_id)

@app.post("/api/upload-consent-json")
async def upload_consent_json(payload: ConsentUploadJson):
    """Receives consent letter text or content via JSON and executes verification."""
    return await process_consent_letter(payload.file_content, filename=payload.filename or "consent_letter.txt", forced_applicant_id=payload.applicant_id)

@app.post("/api/verify-3-portals")
async def verify_3_portals(payload: Verify3PortalsJson):
    """
    Executes 4-Step Multi-Agent Cross-Verification dynamically from user-provided documents:
    1. Consent Form (Digital Security Token & Claims)
    2. MSME Certificate (Company Registry - Port 8002)
    3. Bank Statement (Accountants & Banking - Port 8003)
    4. Tax Records & GSTIN Validation (Port 8001) + Consistency Agent Cross-Check.
    """
    consent_text = payload.consent_content or ""
    msme_text = payload.msme_content or ""
    bank_text = payload.bank_content or ""

    has_consent = bool(consent_text.strip())
    has_msme = bool(msme_text.strip())
    has_bank = bool(bank_text.strip())

    # If user uploaded a combined package in consent_file (e.g. a multi-slide PPTX), extract MSME/Bank parts too
    if has_consent and not has_msme and "UDYAM-" in consent_text.upper():
        msme_text = consent_text
        has_msme = True
    if has_consent and not has_bank and ("INFLOWS" in consent_text.upper() or "CREDITS" in consent_text.upper() or "BANK STATEMENT" in consent_text.upper()):
        bank_text = consent_text
        has_bank = True

    consent_info = parse_consent_document(consent_text) if has_consent else {}
    msme_info = parse_msme_document(msme_text) if has_msme else {}
    bank_info = parse_bank_document(bank_text) if has_bank else {}
    conf_text = payload.confirmation_content or ""
    has_conf = bool(conf_text.strip())
    conf_info = analyze_govt_confirmation_letter(conf_text.encode("utf-8"), "confirmation_letter.txt") if has_conf else {}

    if payload.applicant_id and not consent_info.get("applicant_id"):
        consent_info["applicant_id"] = payload.applicant_id

    if payload.consent_is_fake:
        consent_info["revoked_or_expired"] = True
    if payload.msme_is_fake and has_msme:
        msme_info["status"] = "SUSPENDED"
        msme_info["standing"] = "DEREGISTERED_DELINQUENT"
    if payload.bank_is_fake and has_bank:
        bank_info["operating_cash_flow"] = "NEGATIVE"
        bank_info["cpa_opinion"] = "ADVERSE_DISCREPANCY_DETECTED"
        bank_info["inward_cheque_bounces"] = max(int(bank_info.get("inward_cheque_bounces", 0) or 0), 3)

    active_app = build_dynamic_application(
        consent_info=consent_info,
        msme_info=msme_info,
        bank_info=bank_info,
        has_consent_doc=has_consent,
        has_msme_doc=has_msme,
        has_bank_doc=has_bank,
        confirmation_info=conf_info,
        has_confirmation_doc=has_conf,
    )

    APPLICANTS_STORE[active_app["id"]] = active_app

    # Execute LangGraph Multi-Agent Verification Pipeline
    result = await run_underwriting_pipeline(active_app)
    LATEST_RESULTS[active_app["id"]] = result

    AUDIT_LOGS.append({
        "timestamp": time.time(),
        "type": "A2A_3_PORTALS_VERIFICATION_COMPLETED",
        "applicant_id": active_app["id"],
        "business_name": active_app["business_name"],
        "recommendation": result["recommendation"],
        "risk_score": result["risk_score"],
        "mismatches_count": len(result["mismatches"]),
    })

    return {
        "success": True,
        "applicant_id": active_app["id"],
        "applicant": active_app,
        "extracted_inputs": {
            "consent": consent_info,
            "msme": msme_info,
            "bank": bank_info,
        },
        "verification": result
    }

@app.post("/api/upload-4-portals")
@app.post("/api/upload-3-portals")
async def upload_3_portals(
    consent_file: Optional[UploadFile] = File(None),
    msme_file: Optional[UploadFile] = File(None),
    bank_file: Optional[UploadFile] = File(None),
    confirmation_file: Optional[UploadFile] = File(None),
    applicant_id: Optional[str] = Form(None)
):
    """Accepts uploaded files for all 4 portals (Consent, MSME PDF/Image, Bank Statement PDF, Bank Confirmation Letter) and dispatches over A2A."""
    consent_text = ""
    msme_text = ""
    bank_text = ""
    msme_bytes: Optional[bytes] = None
    bank_bytes: Optional[bytes] = None
    conf_bytes: Optional[bytes] = None

    if consent_file:
        b = await consent_file.read()
        consent_text = extract_text_from_file_bytes(b, consent_file.filename or "")
    if msme_file:
        msme_bytes = await msme_file.read()
        msme_text = extract_text_from_file_bytes(msme_bytes, msme_file.filename or "")
    if bank_file:
        bank_bytes = await bank_file.read()
        bank_text = extract_text_from_file_bytes(bank_bytes, bank_file.filename or "")
    if confirmation_file:
        conf_bytes = await confirmation_file.read()

    has_consent = bool(consent_text.strip())
    has_msme = bool(msme_bytes)
    has_bank = bool(bank_bytes)
    has_conf = bool(conf_bytes)

    # Handle multi-slide package uploaded into consent_file when other slots are blank
    if has_consent and not has_msme and "UDYAM-" in consent_text.upper():
        msme_text = consent_text
        has_msme = True
    if has_consent and not has_bank and ("INFLOWS" in consent_text.upper() or "CREDITS" in consent_text.upper() or "BANK STATEMENT" in consent_text.upper()):
        bank_text = consent_text
        has_bank = True

    consent_info = parse_consent_document(consent_text) if has_consent else {}
    msme_info = analyze_msme_certificate(msme_bytes, msme_file.filename or "msme.pdf") if msme_bytes else (parse_msme_document(msme_text) if has_msme else {})
    bank_info = analyze_bank_statement_pdf(bank_bytes, bank_file.filename or "bank.pdf") if bank_bytes else (parse_bank_document(bank_text) if has_bank else {})
    conf_info = analyze_govt_confirmation_letter(conf_bytes, confirmation_file.filename or "confirmation.pdf") if conf_bytes else {}

    if applicant_id and not consent_info.get("applicant_id"):
        consent_info["applicant_id"] = applicant_id

    active_app = build_dynamic_application(
        consent_info=consent_info,
        msme_info=msme_info,
        bank_info=bank_info,
        has_consent_doc=has_consent,
        has_msme_doc=has_msme,
        has_bank_doc=has_bank,
        confirmation_info=conf_info,
        has_confirmation_doc=has_conf,
    )

    # Pass binary payloads cleanly so Ports 8002 and 8003 perform genuine independent checks
    if msme_bytes and msme_file:
        active_app["msme_document_b64"] = base64.b64encode(msme_bytes).decode("ascii")
        active_app["msme_filename"] = msme_file.filename or "msme_certificate.pdf"
    if bank_bytes and bank_file:
        active_app["bank_document_b64"] = base64.b64encode(bank_bytes).decode("ascii")
        active_app["bank_filename"] = bank_file.filename or "bank_statement.pdf"

    APPLICANTS_STORE[active_app["id"]] = active_app

    result = await run_underwriting_pipeline(active_app)
    LATEST_RESULTS[active_app["id"]] = result

    AUDIT_LOGS.append({
        "timestamp": time.time(),
        "type": "A2A_4_PORTALS_VERIFICATION_COMPLETED",
        "applicant_id": active_app["id"],
        "business_name": active_app["business_name"],
        "recommendation": result["recommendation"],
        "risk_score": result["risk_score"],
        "mismatches_count": len(result["mismatches"]),
    })

    # Strip large base64 blobs from returned applicant object
    clean_applicant = {k: v for k, v in active_app.items() if not k.endswith("_b64")}

    return {
        "success": True,
        "applicant_id": active_app["id"],
        "applicant": clean_applicant,
        "extracted_inputs": {
            "consent": consent_info,
            "msme": msme_info,
            "bank": bank_info,
            "confirmation": conf_info,
        },
        "verification": result
    }

@app.post("/api/verify-manual-input")
async def verify_manual_input(req: ManualLoanInputRequest):
    """Executes multi-agent verification directly from user-entered manual inputs."""
    claimed_rev = parse_currency_amount(req.claimed_annual_revenue)
    official_gst = parse_currency_amount(req.official_gst_sales) if req.official_gst_sales not in (None, "") else 0.0
    bank_credits = parse_currency_amount(req.bank_total_credits)

    is_revoked = req.consent_status.strip().upper() in ("EXPIRED", "REVOKED", "INVALID", "DENIED")
    raw_token = (req.consent_token or "").strip()

    consent_info = {
        "applicant_id": (req.applicant_id or "").strip() or None,
        "business_name": req.business_name.strip(),
        "token": raw_token if raw_token.startswith("CNS-") else None,
        "revoked_or_expired": is_revoked or ("REVOKED" in raw_token.upper()) or ("EXPIRED" in raw_token.upper()),
        "udyam_number": req.msme_udyam_number.strip().upper(),
        "gstin": req.gstin.strip().upper(),
        "bank_account": req.bank_account_number.strip(),
        "bank_name": req.bank_name.strip() or "Commercial Bank",
        "stated_annual_revenue": claimed_rev,
        "claimed_gst_turnover": claimed_rev,
        "claimed_bank_credits": claimed_rev,
        "official_gst_sales": official_gst,
        "stated_entity_status": "ACTIVE",
        "stated_operating_cashflow": req.stated_operating_cashflow.strip().upper() or "POSITIVE",
    }

    msme_status_upper = req.msme_status.strip().upper()
    is_msme_suspended = msme_status_upper in ("SUSPENDED", "CANCELLED", "INACTIVE", "DEREGISTERED")
    msme_info = {
        "udyam_number": req.msme_udyam_number.strip().upper(),
        "legal_name": (req.msme_enterprise_name or req.business_name).strip(),
        "enterprise_type": req.msme_enterprise_type.strip().upper() or "SMALL",
        "major_activity": req.msme_major_activity.strip().upper() or "MANUFACTURING",
        "state_jurisdiction": "India",
        "date_of_incorporation": "2020-01-01",
        "status": "SUSPENDED" if is_msme_suspended else "ACTIVE",
        "standing": "DEREGISTERED_DELINQUENT" if is_msme_suspended else "GOOD_STANDING",
    }

    cf_upper = req.operating_cash_flow.strip().upper()
    bounces = int(req.inward_cheque_bounces or 0)
    bank_info = {
        "bank_name": req.bank_name.strip() or "Commercial Bank",
        "account_number": req.bank_account_number.strip(),
        "account_holder_name": (req.bank_account_holder or req.business_name).strip(),
        "verified_bank_total_credits": bank_credits,
        "verified_bank_total_debits": 0.0,
        "average_bank_balance": 0.0,
        "inward_cheque_bounces": bounces,
        "operating_cash_flow": "NEGATIVE" if cf_upper == "NEGATIVE" else "POSITIVE",
        "cpa_opinion": "ADVERSE_DISCREPANCY_DETECTED" if (cf_upper == "NEGATIVE" or bounces >= 3) else "UNQUALIFIED_CLEAN",
    }

    has_conf_input = bool(
        (req.confirmation_bank_account and req.confirmation_bank_account.strip())
        or (req.confirmation_valid_until and req.confirmation_valid_until.strip())
        or (req.confirmation_issue_date and req.confirmation_issue_date.strip())
    )
    conf_info = {}
    if has_conf_input:
        win = validate_4_day_confirmation_window(
            req.confirmation_issue_date or "",
            req.confirmation_valid_until or "",
        )
        conf_acc = (req.confirmation_bank_account or "").strip().upper()
        masked_c = "NOT_PROVIDED" if not conf_acc else (f"XXXX-{conf_acc.split('-')[-1]}" if "-" in conf_acc else f"XXXX-{conf_acc[-4:]}")
        conf_info = {
            "document_provided": True,
            "authority": (req.confirmation_authority or f"{req.bank_name.strip() or 'Issuing Bank'} Confirmation Desk").strip(),
            "account_holder_name": (req.confirmation_holder_name or req.business_name).strip(),
            "bank_name": req.bank_name.strip() or "Commercial Bank",
            "bank_account_number": conf_acc,
            "bank_account_masked": masked_c,
            "issue_date": win["issue_date"],
            "valid_until": win["valid_until"],
            "days_remaining": win["days_remaining"],
            "date_valid_4_days": win["date_valid_4_days"],
            "validity_reason": win["reason"],
            "tampering_indicators": [],
            "verification_status": win["status"],
        }

    active_app = build_dynamic_application(
        consent_info=consent_info,
        msme_info=msme_info,
        bank_info=bank_info,
        has_consent_doc=True,
        has_msme_doc=True,
        has_bank_doc=True,
        confirmation_info=conf_info,
        has_confirmation_doc=has_conf_input,
    )
    APPLICANTS_STORE[active_app["id"]] = active_app

    result = await run_underwriting_pipeline(active_app)
    LATEST_RESULTS[active_app["id"]] = result

    AUDIT_LOGS.append({
        "timestamp": time.time(),
        "type": "A2A_MANUAL_INPUT_VERIFICATION_COMPLETED",
        "applicant_id": active_app["id"],
        "business_name": active_app["business_name"],
        "recommendation": result["recommendation"],
        "risk_score": result["risk_score"],
        "mismatches_count": len(result["mismatches"]),
    })

    return {
        "success": True,
        "applicant_id": active_app["id"],
        "applicant": active_app,
        "verification": result,
    }

@app.get("/api/agent-cards")
async def get_agent_cards():
    """Discovers and returns all institution Agent Cards in the network."""
    registry = A2ADiscoveryRegistry()
    cards = await registry.discover_all()
    return {name: card.model_dump() for name, card in cards.items()}

@app.get("/api/traces")
async def get_traces():
    """Returns Langfuse execution traces for the verification runs."""
    return GLOBAL_TRACER.get_recent_traces()

@app.get("/api/traces/{trace_id}")
async def get_trace_detail(trace_id: str):
    detail = GLOBAL_TRACER.get_trace_details(trace_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Trace not found")
    return detail

@app.post("/api/officer-decision")
async def submit_officer_decision(dec: OfficerDecisionRequest):
    """Submits the final human loan officer credit decision."""
    app_data = APPLICANTS_STORE.get(dec.applicant_id)
    business_name = dec.business_name or (app_data["business_name"] if app_data else dec.applicant_id)

    decision_record = {
        "applicant_id": dec.applicant_id,
        "business_name": business_name,
        "decision": dec.decision,
        "officer_name": dec.officer_name,
        "notes": dec.notes,
        "timestamp": time.time()
    }
    OFFICER_DECISIONS[dec.applicant_id] = decision_record

    AUDIT_LOGS.append({
        "timestamp": time.time(),
        "type": "LOAN_OFFICER_DECISION",
        **decision_record
    })

    return decision_record

@app.get("/api/audit-logs")
async def get_audit_logs():
    return list(reversed(AUDIT_LOGS))

# Serve static UI files
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
async def serve_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "A2A Loan Verification Network Running. UI loading..."}

if __name__ == "__main__":
    uvicorn.run("agents.lender_agent:app", host="127.0.0.1", port=PORT, log_level="info")
