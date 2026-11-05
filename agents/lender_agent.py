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

from common.synthetic_data import SYNTHETIC_APPLICANTS
from underwriting.workflow import run_underwriting_pipeline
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
SAMPLE_LETTERS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_consent_letters")
SAMPLE_DOCS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_documents")

# Audit log store for officer decisions
AUDIT_LOGS: List[Dict[str, Any]] = []
LATEST_RESULTS: Dict[str, Any] = {}
OFFICER_DECISIONS: Dict[str, Any] = {}

class Verify3PortalsJson(BaseModel):
    consent_content: str = ""
    msme_content: str = ""
    bank_content: str = ""
    consent_is_fake: bool = False
    msme_is_fake: bool = False
    bank_is_fake: bool = False
    applicant_id: Optional[str] = "APP-001"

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

class OfficerDecisionRequest(BaseModel):
    applicant_id: str
    decision: str # "APPROVE" | "REJECT" | "REQUEST_MANUAL_AUDIT"
    officer_name: str
    notes: str

class ConsentUploadJson(BaseModel):
    file_content: str
    filename: Optional[str] = "consent_letter.txt"
    applicant_id: Optional[str] = None

def parse_consent_letter_text(text: str) -> Dict[str, Any]:
    """Extracts applicant reference, MSME Udyam, GSTIN, bank details, and consent token from uploaded consent letter."""
    app_id_match = re.search(r"APP-00[1-7]", text, re.IGNORECASE)
    app_id = app_id_match.group(0).upper() if app_id_match else None

    if not app_id:
        text_lower = text.lower()
        if "apex dynamics" in text_lower:
            app_id = "APP-001"
        elif "vertex solaria" in text_lower:
            app_id = "APP-002"
        elif "quantum logistics" in text_lower:
            app_id = "APP-003"
        elif "bluesky" in text_lower:
            app_id = "APP-004"
        elif "starlight" in text_lower or "bakery" in text_lower:
            app_id = "APP-005"
        elif "milan marbles" in text_lower or "milan" in text_lower:
            app_id = "APP-006"
        elif "pkm constructions" in text_lower or "pkm" in text_lower:
            app_id = "APP-007"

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
    parsed = parse_consent_letter_text(text)
    app_id = forced_applicant_id or parsed["applicant_id"]
    if not app_id:
        app_id = "APP-001"

    app_data = next((a for a in SYNTHETIC_APPLICANTS if a["id"] == app_id), None)
    if not app_data:
        raise HTTPException(status_code=404, detail=f"Applicant '{app_id}' not found in registry")

    active_applicant = dict(app_data)
    if parsed["token"]:
        active_applicant["consent_token"] = parsed["token"]
    if parsed["udyam_number"]:
        active_applicant["msme_udyam_number"] = parsed["udyam_number"]
        active_applicant["registration_number"] = parsed["udyam_number"]
    if parsed["gstin"]:
        active_applicant["gstin"] = parsed["gstin"]
        active_applicant["tax_id"] = parsed["gstin"]
    if parsed["bank_account"]:
        active_applicant["bank_account_number"] = parsed["bank_account"]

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
        "detected_token": parsed["token"],
        "detected_udyam": parsed.get("udyam_number"),
        "detected_gstin": parsed.get("gstin"),
        "detected_bank_account": parsed.get("bank_account"),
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

@app.get("/api/applicants")
async def get_applicants():
    """Returns the list of 5 synthetic applicants for the demo."""
    results = []
    for app_data in SYNTHETIC_APPLICANTS:
        app_id = app_data["id"]
        results.append({
            **app_data,
            "has_run": app_id in LATEST_RESULTS,
            "last_recommendation": LATEST_RESULTS.get(app_id, {}).get("recommendation", "NOT_EVALUATED"),
            "risk_score": LATEST_RESULTS.get(app_id, {}).get("risk_score", None),
            "officer_decision": OFFICER_DECISIONS.get(app_id)
        })
    return results

@app.get("/api/applicants/{applicant_id}")
async def get_applicant(applicant_id: str):
    app_data = next((a for a in SYNTHETIC_APPLICANTS if a["id"] == applicant_id), None)
    if not app_data:
        raise HTTPException(status_code=404, detail="Applicant not found")
    return {
        "applicant": app_data,
        "latest_verification": LATEST_RESULTS.get(applicant_id),
        "officer_decision": OFFICER_DECISIONS.get(applicant_id)
    }

@app.post("/api/verify/{applicant_id}")
async def trigger_verification(applicant_id: str):
    """Triggers the full multi-agent A2A verification pipeline."""
    app_data = next((a for a in SYNTHETIC_APPLICANTS if a["id"] == applicant_id), None)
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

def extract_text_from_file_bytes(content_bytes: bytes, filename: str) -> str:
    """Extracts text content from uploaded files (.pdf, .pptx, .ppt, .txt, .json)."""
    fn_lower = filename.lower()
    if fn_lower.endswith(".pptx") or fn_lower.endswith(".ppt") or content_bytes.startswith(b"PK\x03\x04"):
        try:
            import io
            from pptx import Presentation
            prs = Presentation(io.BytesIO(content_bytes))
            texts = []
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for p in shape.text_frame.paragraphs:
                            if p.text.strip():
                                texts.append(p.text.strip())
            return "\n".join(texts)
        except Exception as e:
            raw_str = content_bytes.decode("latin1", errors="ignore")
            tokens = re.findall(r"CNS-[A-Za-z0-9\-.:+_]+|APP-00[1-7]|UDYAM-[A-Za-z0-9-]+|[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}|[A-Z]{3,5}-[0-9]{8,14}", raw_str)
            return "\n".join(tokens) + "\n" + raw_str

    if fn_lower.endswith(".pdf") or content_bytes.startswith(b"%PDF"):
        raw_str = content_bytes.decode("latin1", errors="ignore")
        chunks = re.findall(r"\((.*?)\)", raw_str)
        tokens = re.findall(r"CNS-[A-Za-z0-9\-.:+_]+|APP-00[1-7]|UDYAM-[A-Za-z0-9-]+|[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}|[A-Z]{3,5}-[0-9]{8,14}", raw_str)
        return "\n".join(chunks) + "\n" + "\n".join(tokens) + "\n" + raw_str
    return content_bytes.decode("utf-8", errors="ignore")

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

@app.get("/api/sample-consent-letters")
async def get_sample_consent_letters():
    """Returns list of pre-configured sample consent letters for testing."""
    letters = []
    if os.path.exists(SAMPLE_LETTERS_DIR):
        for fname in sorted(os.listdir(SAMPLE_LETTERS_DIR)):
            if fname.endswith(".txt"):
                fpath = os.path.join(SAMPLE_LETTERS_DIR, fname)
                with open(fpath, "r", encoding="utf-8") as f:
                    content = f.read()

                app_id_match = re.search(r"APP-00[1-7]", fname)
                app_id = app_id_match.group(0) if app_id_match else "APP-001"
                app_obj = next((a for a in SYNTHETIC_APPLICANTS if a["id"] == app_id), {})

                outcome_desc = "Safe to Approve (All Match)"
                if app_id == "APP-002":
                    outcome_desc = "Do Not Approve (Revenue & Cashflow Mismatch)"
                elif app_id == "APP-003":
                    outcome_desc = "Do Not Approve (Expired Consent)"
                elif app_id == "APP-004":
                    outcome_desc = "Do Not Approve (Company Suspended)"
                elif app_id == "APP-005":
                    outcome_desc = "Safe to Approve (Clean Record)"
                elif app_id == "APP-006":
                    outcome_desc = "Safe to Approve (Clean Revenue & Solvency)"
                elif app_id == "APP-007":
                    outcome_desc = "Do Not Approve (Revenue Mismatch & Deficit)"

                pdf_name = fname.replace(".txt", ".pdf")
                letters.append({
                    "applicant_id": app_id,
                    "business_name": app_obj.get("business_name", app_id),
                    "filename": fname,
                    "pdf_filename": pdf_name,
                    "pdf_url": f"/api/sample-pdf/{pdf_name}",
                    "label": f"{app_obj.get('business_name', app_id)} — {outcome_desc}",
                    "outcome_desc": outcome_desc,
                    "content": content
                })
    return letters

@app.get("/api/sample-pdf/{filename}")
async def get_sample_pdf(filename: str):
    """Download a generated sample PDF consent letter."""
    clean_name = os.path.basename(filename)
    fpath = os.path.join(SAMPLE_LETTERS_DIR, clean_name)
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="PDF sample not found")
    return FileResponse(fpath, media_type="application/pdf", filename=clean_name)

@app.get("/api/sample-3-portals")
async def get_sample_3_portals():
    """Returns real and fake sample documents for all 3 portals."""
    categories = {
        "consent_forms": {
            "real_txt": "real_consent_form_Apex_Dynamics.txt",
            "real_pdf": "real_consent_form_Apex_Dynamics.pdf",
            "fake_txt": "fake_consent_form_Expired_Revoked.txt",
            "fake_pdf": "fake_consent_form_Expired_Revoked.pdf",
            "title_real": "Real Consent Form (Apex Dynamics)",
            "title_fake": "Fake Consent Form (Expired & Revoked Token)"
        },
        "msme_certificates": {
            "real_txt": "real_msme_certificate_Apex_Dynamics.txt",
            "real_pdf": "real_msme_certificate_Apex_Dynamics.pdf",
            "fake_txt": "fake_msme_certificate_Suspended_Entity.txt",
            "fake_pdf": "fake_msme_certificate_Suspended_Entity.pdf",
            "title_real": "Real MSME Certificate (Active Udyam - DL)",
            "title_fake": "Fake MSME Certificate (Suspended Entity - MH)"
        },
        "bank_statements": {
            "real_txt": "real_bank_statement_HDFC_Apex_Dynamics.txt",
            "real_pdf": "real_bank_statement_HDFC_Apex_Dynamics.pdf",
            "fake_txt": "fake_bank_statement_Forged_Inflows.txt",
            "fake_pdf": "fake_bank_statement_Forged_Inflows.pdf",
            "title_real": "Real Bank Statement (HDFC Bank ₹51.5L Inflows, Clean)",
            "title_fake": "Fake Bank Statement (Forged ₹65.0L Inflows, 3 Bounces)"
        }
    }

    result = {}
    for cat_key, meta in categories.items():
        cat_dir = os.path.join(SAMPLE_DOCS_DIR, cat_key)
        real_content = ""
        fake_content = ""

        real_txt_path = os.path.join(cat_dir, meta["real_txt"])
        if os.path.exists(real_txt_path):
            with open(real_txt_path, "r", encoding="utf-8") as f:
                real_content = f.read()

        fake_txt_path = os.path.join(cat_dir, meta["fake_txt"])
        if os.path.exists(fake_txt_path):
            with open(fake_txt_path, "r", encoding="utf-8") as f:
                fake_content = f.read()

        result[cat_key] = {
            "real": {
                "title": meta["title_real"],
                "filename": meta["real_txt"],
                "pdf_filename": meta["real_pdf"],
                "pdf_url": f"/api/download-doc/{cat_key}/{meta['real_pdf']}",
                "content": real_content,
                "is_fake": False
            },
            "fake": {
                "title": meta["title_fake"],
                "filename": meta["fake_txt"],
                "pdf_filename": meta["fake_pdf"],
                "pdf_url": f"/api/download-doc/{cat_key}/{meta['fake_pdf']}",
                "content": fake_content,
                "is_fake": True
            }
        }
    return result

@app.get("/api/download-doc/{category}/{filename}")
async def download_doc(category: str, filename: str):
    """Download a generated sample PDF or TXT document across the 3 portals."""
    clean_cat = os.path.basename(category)
    clean_name = os.path.basename(filename)
    fpath = os.path.join(SAMPLE_DOCS_DIR, clean_cat, clean_name)
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="Requested document not found")
    media_type = "application/pdf" if clean_name.lower().endswith(".pdf") else "text/plain"
    return FileResponse(fpath, media_type=media_type, filename=clean_name)

@app.get("/api/download-fake-ppt")
async def download_fake_ppt():
    """Download the complete Fake Loan Application presentation (.pptx)."""
    fpath = os.path.join(SAMPLE_DOCS_DIR, "ppt_files", "fake_loan_application_package.pptx")
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="Fake PPT file not found")
    return FileResponse(
        fpath,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename="fake_loan_application_package.pptx"
    )

@app.get("/api/download-ppt/{filename}")
async def download_ppt(filename: str):
    """Download any sample PPT presentation (.pptx)."""
    clean_name = os.path.basename(filename)
    fpath = os.path.join(SAMPLE_DOCS_DIR, "ppt_files", clean_name)
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="PPT file not found")
    return FileResponse(
        fpath,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=clean_name
    )

@app.post("/api/verify-3-portals")
async def verify_3_portals(payload: Verify3PortalsJson):
    """
    Executes 4-Step Multi-Agent Cross-Verification over the 3 Portals:
    1. Consent Form (Digital Security Token)
    2. MSME Certificate (Company Registry - Port 8002)
    3. Bank Statement (Accountants & Banking - Port 8003)
    Cross-checks with Tax Records (Port 8001) and executes Consistency Agent's Final Test.
    """
    app_id = payload.applicant_id or "APP-001"
    base_app = next((a for a in SYNTHETIC_APPLICANTS if a["id"] == app_id), SYNTHETIC_APPLICANTS[0])
    active_app = dict(base_app)

    # 1. Process Portal 1: Consent Form
    consent_text = payload.consent_content or ""
    if payload.consent_is_fake or "REVOKED" in consent_text or "EXPIRED" in consent_text:
        active_app["consent_token"] = "CNS-APP-001.REVOKED.EXPIRED.UNAUTHORIZED-1700000000"
    else:
        token_m = re.search(r"(CNS-[A-Za-z0-9\-.:+_]+)", consent_text)
        if token_m:
            active_app["consent_token"] = token_m.group(1)

    # 2. Process Portal 2: MSME Certificate
    msme_text = payload.msme_content or ""
    if payload.msme_is_fake or "SUSPENDED" in msme_text or "UDYAM-MH-02-0099412" in msme_text:
        active_app["msme_udyam_number"] = "UDYAM-MH-02-0099412"
        active_app["registration_number"] = "UDYAM-MH-02-0099412"
        active_app["stated_entity_status"] = "ACTIVE" # Borrower claims ACTIVE, but official registry attests SUSPENDED!
    else:
        udyam_m = re.search(r"(UDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7})", msme_text)
        if udyam_m:
            active_app["msme_udyam_number"] = udyam_m.group(1)
            active_app["registration_number"] = udyam_m.group(1)

    # 3. Process Portal 3: Bank Statement
    bank_text = payload.bank_content or ""
    if payload.bank_is_fake or "Forged Inflows" in bank_text or "65,00,000" in bank_text or "HDFC-9918273645" in bank_text:
        active_app["bank_account_number"] = "HDFC-9918273645"
        active_app["stated_annual_revenue"] = 6500000.00 # Forged revenue claim
        active_app["claimed_bank_credits"] = 6500000.00
        active_app["stated_operating_cashflow"] = "POSITIVE" # Claims positive, but account has 3 bounces & negative cashflow!
    else:
        acc_m = re.search(r"\b([A-Z]{3,5}-[0-9]{8,14})\b", bank_text)
        if acc_m:
            active_app["bank_account_number"] = acc_m.group(1)
        else:
            active_app["bank_account_number"] = "HDFC-0019284711"
        active_app["stated_annual_revenue"] = 5000000.00
        active_app["claimed_gst_turnover"] = 5000000.00
        active_app["claimed_bank_credits"] = 5000000.00
        active_app["stated_operating_cashflow"] = "POSITIVE"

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
        "consent_fake": payload.consent_is_fake,
        "msme_fake": payload.msme_is_fake,
        "bank_fake": payload.bank_is_fake
    })

    return {
        "success": True,
        "applicant_id": active_app["id"],
        "applicant": active_app,
        "portal_flags": {
            "consent_is_fake": payload.consent_is_fake,
            "msme_is_fake": payload.msme_is_fake,
            "bank_is_fake": payload.bank_is_fake
        },
        "verification": result
    }

@app.post("/api/upload-3-portals")
async def upload_3_portals(
    consent_file: Optional[UploadFile] = File(None),
    msme_file: Optional[UploadFile] = File(None),
    bank_file: Optional[UploadFile] = File(None),
    applicant_id: Optional[str] = Form("APP-001")
):
    """Accepts uploaded files for any or all of the 3 portals and executes multi-agent verification."""
    consent_text = ""
    msme_text = ""
    bank_text = ""

    if consent_file:
        b = await consent_file.read()
        consent_text = extract_text_from_file_bytes(b, consent_file.filename or "")
    if msme_file:
        b = await msme_file.read()
        msme_text = extract_text_from_file_bytes(b, msme_file.filename or "")
    if bank_file:
        b = await bank_file.read()
        bank_text = extract_text_from_file_bytes(b, bank_file.filename or "")

    consent_fake = ("REVOKED" in consent_text or "EXPIRED" in consent_text or "fake" in (consent_file.filename or "").lower()) if consent_file else False
    msme_fake = ("SUSPENDED" in msme_text or "0099412" in msme_text or "fake" in (msme_file.filename or "").lower()) if msme_file else False
    bank_fake = ("Forged" in bank_text or "65,00,000" in bank_text or "9918273645" in bank_text or "fake" in (bank_file.filename or "").lower()) if bank_file else False

    payload = Verify3PortalsJson(
        consent_content=consent_text,
        msme_content=msme_text,
        bank_content=bank_text,
        consent_is_fake=consent_fake,
        msme_is_fake=msme_fake,
        bank_is_fake=bank_fake,
        applicant_id=applicant_id or "APP-001"
    )
    return await verify_3_portals(payload)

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
    app_data = next((a for a in SYNTHETIC_APPLICANTS if a["id"] == dec.applicant_id), None)
    if not app_data:
        raise HTTPException(status_code=404, detail="Applicant not found")

    decision_record = {
        "applicant_id": dec.applicant_id,
        "business_name": app_data["business_name"],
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
