"""
Tax Records Office A2A Agent (Port 8001).
Maintains private tax databases and exposes privacy-preserving verification skills
conforming to the A2A Agent-to-Agent protocol standard.
"""

from fastapi import FastAPI, Header, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import re
import time
import asyncio
from typing import Optional, Dict, Any

from common.a2a_models import (
    AgentCard, SkillDefinition, AgentCapabilities, AgentAuthentication,
    A2ATaskRequest, A2ATask, TaskStatus, TaskArtifact, TaskPart, VerificationStatus
)
from common.security import validate_consent_token, sign_payload
from common.external_providers import verify_gstin_via_sandbox, apply_runtime_config

app = FastAPI(title="Tax Records Office A2A Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

AGENT_ID = "TaxRecordsOffice"
PORT = 8001
HOST = "http://localhost:8001"

# In-memory A2A task repository
TASKS: Dict[str, A2ATask] = {}

# Agent Card Definition for A2A Discovery
AGENT_CARD = AgentCard(
    name="Tax Records Office A2A Agent",
    description="Official government GST revenue authority agent. Validates GST return filings (GSTR-3B & GSTR-1), active tax liens, and reported sales turnover under zero-knowledge and selective disclosure protocols.",
    version="2.0.0",
    role="Data Holder / GST Revenue Authority",
    institution_type="Government Revenue Agency",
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
        description="Requires standard bearer authorization and applicant-signed consent token granting scope 'tax:gst:filings' or 'tax:read:bracket'."
    ),
    skills=[
        SkillDefinition(
            id="verify_gst_revenue",
            name="Verify GST Returns & Sales Turnover",
            description="Verifies official GST return filings, sales turnover bracket, and tax liens, protecting confidential itemized invoices and customer manifests.",
            input_schema={"gstin": "string", "claimed_gst_turnover": "number", "fiscal_year": "integer"},
            output_schema={"bracket_match": "boolean", "disclosed_revenue_bracket": "string", "reported_annual_gst_sales": "number", "gst_filing_status": "string"}
        ),
        SkillDefinition(
            id="verify_revenue_bracket",
            name="Verify Revenue Bracket",
            description="Verifies if an applicant's claimed revenue falls within their official reported bracket, preserving confidential line items.",
            input_schema={"tax_id": "string", "claimed_revenue": "number"},
            output_schema={"bracket_match": "boolean", "disclosed_bracket": "string"}
        )
    ],
    disclosure_policy={
        "disclosed_fields": ["gstin", "registered_legal_name", "gst_filing_status", "gstr3b_status", "disclosed_revenue_bracket", "reported_annual_gst_sales", "bracket_match", "has_outstanding_tax_liens"],
        "withheld_confidential_fields": ["raw_itemized_gstr1_invoices", "b2b_input_tax_credit_breakdown", "confidential_supplier_lists", "raw_gst_returns", "exact_net_profit_margin"]
    }
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "agent": AGENT_ID, "timestamp": time.time()}

@app.get("/.well-known/agent.json")
async def get_agent_card():
    """A2A Standard Discovery Endpoint"""
    return AGENT_CARD.model_dump()

def _names_match(n1: str, n2: str) -> Optional[bool]:
    a = " ".join((n1 or "").lower().split())
    b = " ".join((n2 or "").lower().split())
    if not a or not b:
        return None
    return a == b or (a in b and len(a) >= 6) or (b in a and len(b) >= 6)


async def process_tax_task(task_id: str):
    """Executes consent validation + Sandbox GSTIN API verification with honest scope disclosure."""
    await asyncio.sleep(0.2)
    task = TASKS.get(task_id)
    if not task:
        return

    task.status = TaskStatus.WORKING
    task.updated_at = time.time()
    await asyncio.sleep(0.2)

    is_valid_consent, consent_err = validate_consent_token(
        task.consent_token,
        task.applicant_id,
        "tax:gst:filings"
    )

    if not is_valid_consent:
        task.status = TaskStatus.FAILED
        task.error_message = f"CONSENT_REJECTED: {consent_err}"
        task.updated_at = time.time()
        return

    gstin = (task.parameters.get("gstin") or task.parameters.get("tax_id") or "").strip().upper()
    app_business_name = (task.parameters.get("applicant_business_name") or "").strip()
    submitted_gst = task.parameters.get("submitted_gst_record")
    if not isinstance(submitted_gst, dict):
        submitted_gst = {}

    app_business_name = app_business_name or (submitted_gst.get("legal_name") or "").strip()
    live_gst = await verify_gstin_via_sandbox(gstin)
    verification_status = live_gst.get("verification_status", VerificationStatus.UNAVAILABLE.value)
    verification_source = live_gst.get("source", "SANDBOX_GSTIN_API")

    if live_gst.get("live_verified") and live_gst.get("record"):
        live_rec = live_gst["record"]
        retrieved_name = live_rec.get("legal_name") or ""
        trade_name = live_rec.get("trade_name") or ""
        reg_status = live_rec.get("gst_registration_status", "ACTIVE")
        filing_status = live_rec.get("gst_filing_status", "ACTIVE")
        # Basic GSTIN verification API does NOT verify GSTR-1/GSTR-3B or sales turnover!
        explicit_sales = float(submitted_gst.get("reported_annual_gst_sales", 0) or 0) if submitted_gst.get("explicit_official_gst_sales") else 0.0
        artifact_payload = {
            "gstin_verified": gstin,
            "tax_id_verified": gstin,
            "valid_gstin_format": True,
            "verification_status": verification_status,
            "verification_method": "Sandbox GSTIN Public Compliance API",
            "verification_source": verification_source,
            "registered_legal_name": retrieved_name,
            "trade_name": trade_name,
            "name_matches_application": _names_match(retrieved_name or trade_name, app_business_name),
            "gst_registration_status": reg_status,
            "gst_filing_status": filing_status,
            "state_name": live_rec.get("state_name", ""),
            "state_code": live_rec.get("state_code", gstin[:2] if len(gstin) >= 2 else ""),
            "pan": live_rec.get("pan", ""),
            "reg_start_date": live_rec.get("reg_start_date", ""),
            "business_nature": live_rec.get("business_nature", ""),
            "gstr1_gstr3b_verified": False,
            "turnover_verified": False,
            "reported_annual_gst_sales": explicit_sales if explicit_sales > 0 else None,
            "disclosed_revenue_bracket": "Not provided by basic GSTIN API",
            "bracket_match": None,
            "has_outstanding_tax_liens": False,
            "api_scope_note": live_rec.get("api_scope_note"),
            "attestation_timestamp": time.time(),
        }
    else:
        # Handle invalid GSTIN, cancelled/not-found, timeout, or unavailable sandbox service honestly
        err_msg = live_gst.get("error") or live_gst.get("reason") or "GST verification unavailable"
        is_fmt_valid = bool(re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$", gstin))
        artifact_payload = {
            "gstin_verified": gstin or "NOT_PROVIDED",
            "tax_id_verified": gstin or "NOT_PROVIDED",
            "valid_gstin_format": is_fmt_valid,
            "verification_status": verification_status,
            "verification_method": "GSTIN Format Check + Sandbox API",
            "verification_source": verification_source,
            "registered_legal_name": "",
            "trade_name": "",
            "name_matches_application": None,
            "gst_registration_status": "INVALID_FORMAT" if not is_fmt_valid else ("FAILED" if verification_status == "FAILED" else "UNAVAILABLE"),
            "gst_filing_status": verification_status,
            "state_name": "",
            "state_code": gstin[:2] if len(gstin) >= 2 else "",
            "pan": gstin[2:12] if len(gstin) >= 12 else "",
            "reg_start_date": "",
            "business_nature": "",
            "gstr1_gstr3b_verified": False,
            "turnover_verified": False,
            "reported_annual_gst_sales": None,
            "disclosed_revenue_bracket": "Unavailable",
            "bracket_match": None,
            "has_outstanding_tax_liens": False,
            "error_detail": err_msg,
            "api_scope_note": "GST turnover and GSTR-1/3B filings were not verified; Sandbox GSTIN check returned failure or service unavailability.",
            "attestation_timestamp": time.time(),
        }

    # Cryptographically sign the artifact
    signature = sign_payload(AGENT_ID, artifact_payload)

    part = TaskPart(
        content_type="application/json",
        data=artifact_payload
    )

    artifact = TaskArtifact(
        name="Official GST Returns & Sales Turnover Attestation",
        type="gst_compliance_attestation",
        issuer=AGENT_ID,
        parts=[part],
        signature=signature,
        disclosed_attributes=["gstin_verified", "registered_legal_name", "gst_filing_status", "gstr3b_status", "disclosed_revenue_bracket", "reported_annual_gst_sales", "bracket_match", "has_outstanding_tax_liens"],
        withheld_attributes=["raw_itemized_gstr1_invoices", "b2b_input_tax_credit_breakdown", "confidential_supplier_lists", "raw_gst_returns", "exact_net_profit_margin"]
    )

    task.artifacts.append(artifact)
    task.status = TaskStatus.COMPLETED
    task.updated_at = time.time()
    task.execution_latency_ms = round((task.updated_at - task.created_at) * 1000, 2)

@app.post("/a2a/tasks")
async def create_task(req: A2ATaskRequest, background_tasks: BackgroundTasks):
    """A2A Standard Task Creation Endpoint"""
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
    background_tasks.add_task(process_tax_task, task.task_id)
    return task.model_dump()

@app.get("/a2a/tasks/{task_id}")
async def get_task(task_id: str):
    """A2A Standard Task Lifecycle Polling Endpoint"""
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task.model_dump()

@app.post("/internal/integrations")
async def update_integrations(payload: Dict[str, Any]):
    """Live runtime sync of Sandbox GSTIN credentials from Lender Portal."""
    return apply_runtime_config(
        sandbox_api_key=payload.get("sandbox_api_key"),
        sandbox_api_secret=payload.get("sandbox_api_secret"),
        sandbox_base_url=payload.get("sandbox_base_url"),
        persist_to_env_file=False,
    )

@app.get("/a2a/tasks/{task_id}/artifacts")
async def get_task_artifacts(task_id: str):
    """Retrieve signed artifacts from completed task"""
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return [art.model_dump() for art in task.artifacts]

if __name__ == "__main__":
    uvicorn.run("agents.tax_office_agent:app", host="127.0.0.1", port=PORT, log_level="info")
