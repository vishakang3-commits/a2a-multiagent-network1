"""
Company Registry A2A Agent (Port 8002).
Maintains official Secretary of State corporate registration records and
discloses verified corporate status and standing via A2A Task Artifacts.
"""

from fastapi import FastAPI, Header, HTTPException, Query, BackgroundTasks, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import base64
import re
import time
import asyncio
from typing import Optional, Dict, Any

from common.a2a_models import (
    AgentCard, SkillDefinition, AgentCapabilities, AgentAuthentication,
    A2ATaskRequest, A2ATask, TaskStatus, TaskArtifact, TaskPart, VerificationStatus
)
from common.security import validate_consent_token, sign_payload
from common.external_providers import verify_udyam_via_surepass, apply_runtime_config
from common.document_security import analyze_msme_certificate

app = FastAPI(title="Company Registry A2A Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

AGENT_ID = "CompanyRegistry"
PORT = 8002
HOST = "http://localhost:8002"

TASKS: Dict[str, A2ATask] = {}

AGENT_CARD = AgentCard(
    name="Company Registry & MSME Udyam A2A Agent",
    description="Official government registrar agent for India MSME Udyam Certificates, enterprise classification (Micro, Small, Medium), corporate standing, and legal identity verification.",
    version="2.0.0",
    role="Data Holder / India MSME Udyam Authority",
    institution_type="Government Registrar",
    endpoints={
        "agent_card": f"{HOST}/.well-known/agent.json",
        "tasks": f"{HOST}/a2a/tasks",
        "health": f"{HOST}/health"
    },
    capabilities=AgentCapabilities(
        streaming=False,
        push_notifications=False,
        supported_content_types=["application/json"]
    ),
    authentication=AgentAuthentication(
        type="bearer_token_and_consent",
        required_headers=["Authorization", "X-A2A-Consent-Token"],
        description="Requires standard bearer authorization and applicant consent token for scope 'registry:msme:udyam' or 'registry:read:status'."
    ),
    skills=[
        SkillDefinition(
            id="verify_msme_standing",
            name="Verify MSME Udyam Certificate & Legal Standing",
            description="Validates that the business holds an active MSME Udyam Registration, enterprise type (Micro/Small/Medium), major activity, and active legal charter.",
            input_schema={"msme_udyam_number": "string", "jurisdiction": "string"},
            output_schema={"status": "string", "standing": "string", "enterprise_type": "string", "is_authorized": "boolean"}
        ),
        SkillDefinition(
            id="verify_corporate_standing",
            name="Verify Corporate Charter & Good Standing",
            description="Validates that the company holds an active charter, is in good standing, and is authorized to transact commercial business.",
            input_schema={"registration_number": "string", "jurisdiction": "string"},
            output_schema={"status": "string", "standing": "string", "is_authorized": "boolean"}
        )
    ],
    disclosure_policy={
        "disclosed_fields": ["udyam_number", "registered_legal_name", "enterprise_type", "major_activity", "status", "standing", "state_jurisdiction", "date_of_incorporation"],
        "withheld_confidential_fields": ["investment_in_plant_machinery_audit", "promoter_aadhaar_and_pan_hashes", "factory_inspection_reports", "internal_filing_dockets"]
    }
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "agent": AGENT_ID, "timestamp": time.time()}

@app.get("/.well-known/agent.json")
async def get_agent_card():
    """A2A Standard Discovery Endpoint"""
    return AGENT_CARD.model_dump()

async def process_registry_task(task_id: str):
    await asyncio.sleep(0.25)
    task = TASKS.get(task_id)
    if not task:
        return

    task.status = TaskStatus.WORKING
    task.updated_at = time.time()
    await asyncio.sleep(0.35)

    is_valid_consent, consent_err = validate_consent_token(
        task.consent_token,
        task.applicant_id,
        "registry:msme:udyam"
    )

    if not is_valid_consent:
        task.status = TaskStatus.FAILED
        task.error_message = f"CONSENT_REJECTED: {consent_err}"
        task.updated_at = time.time()
        return

    reg_num = (task.parameters.get("msme_udyam_number") or task.parameters.get("registration_number") or "").strip().upper()
    doc_b64 = task.parameters.get("document_bytes_b64")
    doc_filename = task.parameters.get("document_filename") or "msme_certificate.pdf"
    submitted_msme = task.parameters.get("submitted_msme_record")
    app_name = (task.parameters.get("applicant_business_name") or "").strip()
    gst_name = (task.parameters.get("gst_legal_name") or "").strip()

    # If raw PDF or Image bytes were dispatched over A2A, inspect directly on Port 8002
    if doc_b64:
        try:
            raw_bytes = base64.b64decode(doc_b64)
            analyzed = analyze_msme_certificate(raw_bytes, doc_filename)
            submitted_msme = analyzed
        except Exception as exc:
            submitted_msme = {"document_provided": True, "udyam_number": reg_num, "tampering_indicators": [f"Binary decode error: {exc}"]}

    if not isinstance(submitted_msme, dict):
        submitted_msme = {"document_provided": False, "udyam_number": reg_num, "legal_name": app_name}

    effective_udyam = (submitted_msme.get("udyam_number") or reg_num).strip().upper()
    is_valid_udyam_fmt = bool(re.match(r"^UDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7}$", effective_udyam))
    doc_provided = submitted_msme.get("document_provided", True)
    qr_info = submitted_msme.get("qr_analysis") or {
        "qr_detected": False,
        "qr_content_type": "NONE",
        "qr_domain_allowlisted": None,
        "qr_certificate_match": "NO_QR_FOUND",
        "qr_mismatches": [],
    }
    tampering_indicators = list(submitted_msme.get("tampering_indicators") or [])
    forensics = submitted_msme.get("forensics") or {}

    # Attempt official/Surepass online verification ONLY if authorized token is configured
    live_res = (
        await verify_udyam_via_surepass(effective_udyam)
        if (effective_udyam and is_valid_udyam_fmt)
        else {"live_verified": False, "api_configured": False, "source": "FORMAT_OR_MISSING"}
    )
    official_attempted = bool(live_res.get("api_configured"))

    if live_res.get("live_verified") and live_res.get("record"):
        live_rec = live_res["record"]
        verification_status = VerificationStatus.LIVE_VERIFIED.value
        verification_source = live_res.get("source", "SUREPASS_UDYAM_API")
        enterprise_name = live_rec.get("legal_name") or submitted_msme.get("legal_name", "")
        status_val = live_rec.get("status", "ACTIVE")
        standing_val = live_rec.get("standing", "GOOD_STANDING")
        confidence = 0.92
    elif live_res.get("not_found"):
        verification_status = VerificationStatus.FAILED.value
        verification_source = "SUREPASS_UDYAM_API"
        enterprise_name = submitted_msme.get("legal_name", "")
        status_val = "NOT_FOUND_IN_UDYAM"
        standing_val = "UNREGISTERED_OR_INVALID_UDYAM"
        confidence = 0.2
    else:
        # Official live Udyam API is unavailable -> strictly DOCUMENT_CHECKED, MANUAL_REVIEW, or FAILED (NEVER LIVE_VERIFIED!)
        verification_source = "MSME_DOCUMENT_AND_QR_CHECK"
        enterprise_name = (submitted_msme.get("legal_name") or "").strip()
        status_val = submitted_msme.get("status", "ACTIVE")
        standing_val = submitted_msme.get("standing", "GOOD_STANDING")

        if not doc_provided:
            verification_status = VerificationStatus.MANUAL_REVIEW.value
            status_val = "MISSING_DOCUMENT"
            standing_val = "DOCUMENT_NOT_PROVIDED"
            confidence = 0.0
        elif not effective_udyam or not is_valid_udyam_fmt:
            verification_status = VerificationStatus.FAILED.value
            status_val = "INVALID_UDYAM_FORMAT"
            standing_val = "INVALID_OR_MISSING_UDYAM_FORMAT"
            confidence = 0.15
        elif status_val == "SUSPENDED" or qr_info.get("qr_certificate_match") == "MISMATCH" or qr_info.get("qr_domain_allowlisted") is False:
            verification_status = VerificationStatus.FAILED.value
            confidence = 0.25
        elif tampering_indicators or not enterprise_name or not qr_info.get("qr_detected"):
            # Inconclusive checks (e.g., tampering indicators or no verifiable QR) -> require manual officer review
            verification_status = VerificationStatus.MANUAL_REVIEW.value
            confidence = 0.55 if not tampering_indicators else 0.35
        else:
            verification_status = VerificationStatus.DOCUMENT_CHECKED.value
            confidence = 0.72

    # Name match comparisons
    def _norm(s: str) -> str:
        return " ".join((s or "").lower().split())

    msme_app_match = (_norm(enterprise_name) == _norm(app_name)) if (enterprise_name and app_name) else None
    msme_gst_match = (_norm(enterprise_name) == _norm(gst_name)) if (enterprise_name and gst_name) else None

    is_active = (status_val == "ACTIVE" and standing_val == "GOOD_STANDING")
    artifact_payload = {
        "extracted_udyam_number": effective_udyam or "NOT_PROVIDED",
        "udyam_number_verified": effective_udyam or "NOT_PROVIDED",
        "registration_number_verified": effective_udyam or "NOT_PROVIDED",
        "udyam_format_valid": is_valid_udyam_fmt,
        "extracted_enterprise_name": enterprise_name,
        "legal_name": enterprise_name,
        "registered_legal_name": enterprise_name,
        "enterprise_type": submitted_msme.get("enterprise_type", "SMALL"),
        "major_activity": submitted_msme.get("major_activity", "MANUFACTURING"),
        "registration_date": submitted_msme.get("date_of_incorporation", ""),
        "date_of_incorporation": submitted_msme.get("date_of_incorporation", ""),
        "formation_date": submitted_msme.get("date_of_incorporation", ""),
        "address": submitted_msme.get("address", submitted_msme.get("state_jurisdiction", "")),
        "jurisdiction": submitted_msme.get("state_jurisdiction", "India"),
        "state_jurisdiction": submitted_msme.get("state_jurisdiction", "India"),
        "status": status_val,
        "standing": standing_val,
        "is_active_and_good_standing": is_active,
        "qr_detected": qr_info.get("qr_detected", False),
        "qr_content_type": qr_info.get("qr_content_type", "NONE"),
        "qr_hostname": qr_info.get("qr_hostname", ""),
        "qr_domain_allowlisted": qr_info.get("qr_domain_allowlisted"),
        "qr_certificate_match": qr_info.get("qr_certificate_match", "NO_QR_FOUND"),
        "msme_vs_application_name_match": msme_app_match,
        "msme_vs_gst_name_match": msme_gst_match,
        "tampering_indicators": tampering_indicators,
        "tampering_risk": submitted_msme.get("tampering_risk", forensics.get("tampering_risk", "LOW")),
        "official_verification_attempted": official_attempted,
        "verification_source": verification_source,
        "verification_method": "Live Udyam API" if verification_status == "LIVE_VERIFIED" else "Document + OpenCV QR + PDF Forensic Inspection",
        "verification_status": verification_status,
        "confidence_score": confidence,
        "qr_security_note": "QR decoding and PDF layout inspection alone cannot prove current live Udyam registration without authorized government verification.",
        "attestation_timestamp": time.time(),
    }

    signature = sign_payload(AGENT_ID, artifact_payload)

    part = TaskPart(
        content_type="application/json",
        data=artifact_payload
    )

    artifact = TaskArtifact(
        name="Official MSME Udyam Certificate & Standing Attestation",
        type="msme_registry_attestation",
        issuer=AGENT_ID,
        parts=[part],
        signature=signature,
        disclosed_attributes=["registered_legal_name", "enterprise_type", "major_activity", "status", "standing", "is_active_and_good_standing", "date_of_incorporation"],
        withheld_attributes=["investment_in_plant_machinery_audit", "promoter_aadhaar_and_pan_hashes", "factory_inspection_reports", "internal_filing_dockets"]
    )

    task.artifacts.append(artifact)
    task.status = TaskStatus.COMPLETED
    task.updated_at = time.time()
    task.execution_latency_ms = round((task.updated_at - task.created_at) * 1000, 2)

@app.post("/a2a/tasks")
async def create_task(req: A2ATaskRequest, background_tasks: BackgroundTasks):
    task = A2ATask(
        client_id=req.client_id,
        target_agent=AGENT_ID,
        skill_id=req.skill_id,
        applicant_id=req.applicant_id,
        parameters=req.parameters,
        consent_token=req.consent_token,
        status=TaskStatus.SUBMITTED
    )
    TASKS[task.task_id] = task
    background_tasks.add_task(process_registry_task, task.task_id)
    return task.model_dump()

@app.get("/a2a/tasks/{task_id}")
async def get_task(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task.model_dump()

@app.post("/api/verify-msme-file")
async def verify_msme_file_direct(file: UploadFile = File(...)):
    """Direct MSME Certificate PDF/Image analysis endpoint (no live government scraping)."""
    b = await file.read()
    return analyze_msme_certificate(b, file.filename or "msme_certificate.pdf")

@app.post("/internal/integrations")
async def update_integrations(payload: Dict[str, Any]):
    """Live runtime sync of Surepass & Gemini credentials from Lender Portal."""
    return apply_runtime_config(
        surepass_token=payload.get("surepass_token"),
        surepass_base_url=payload.get("surepass_base_url"),
        gemini_api_key=payload.get("gemini_api_key"),
        gemini_model=payload.get("gemini_model"),
        persist_to_env_file=False,
    )

@app.get("/a2a/tasks/{task_id}/artifacts")
async def get_task_artifacts(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return [art.model_dump() for art in task.artifacts]

if __name__ == "__main__":
    uvicorn.run("agents.company_registry_agent:app", host="127.0.0.1", port=PORT, log_level="info")
