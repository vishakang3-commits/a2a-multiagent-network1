"""
Tax Records Office A2A Agent (Port 8001).
Maintains private tax databases and exposes privacy-preserving verification skills
conforming to the A2A Agent-to-Agent protocol standard.
"""

from fastapi import FastAPI, Header, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import time
import asyncio
from typing import Optional, Dict, Any

from common.a2a_models import (
    AgentCard, SkillDefinition, AgentCapabilities, AgentAuthentication,
    A2ATaskRequest, A2ATask, TaskStatus, TaskArtifact, TaskPart
)
from common.security import validate_consent_token, sign_payload
from common.synthetic_data import TAX_OFFICE_PRIVATE_DATABASE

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

async def process_tax_task(task_id: str):
    """Simulates asynchronous task processing and selective disclosure artifact generation."""
    await asyncio.sleep(0.3) # Network & processing latency
    task = TASKS.get(task_id)
    if not task:
        return

    task.status = TaskStatus.WORKING
    task.updated_at = time.time()
    await asyncio.sleep(0.4)

    # Validate consent token (requires tax:gst:filings or tax:read:bracket)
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

    # Extract GSTIN or Tax ID
    gstin = task.parameters.get("gstin") or task.parameters.get("tax_id")
    claimed_rev = float(task.parameters.get("claimed_gst_turnover") or task.parameters.get("claimed_annual_revenue", 0))

    record = TAX_OFFICE_PRIVATE_DATABASE.get(gstin)
    if not record:
        task.status = TaskStatus.FAILED
        task.error_message = f"NOT_FOUND: No official GST / Tax record found on file for identifier {gstin}"
        task.updated_at = time.time()
        return

    # Check revenue bracket match
    bracket_min = record.get("bracket_min", 0)
    bracket_max = record.get("bracket_max", 0)
    bracket_match = (bracket_min <= claimed_rev <= bracket_max)

    # Build Privacy-Preserving Attestation (Selective Disclosure of Sensitive GST Data)
    artifact_payload = {
        "gstin_verified": gstin,
        "tax_id_verified": gstin,
        "registered_legal_name": record.get("legal_name", ""),
        "fiscal_year_verified": record.get("filing_year", 2025),
        "gst_filing_status": record.get("gst_filing_status", record.get("filing_status", "ACTIVE_REGULAR")),
        "filing_status": record.get("filing_status", "ACTIVE_REGULAR"),
        "gstr3b_status": record.get("gstr3b_status", "FILED_CURRENT"),
        "gstr1_status": record.get("gstr1_status", "FILED_CURRENT"),
        "disclosed_revenue_bracket": record.get("gst_turnover_bracket", record.get("revenue_bracket", "")),
        "reported_annual_gst_sales": record.get("reported_annual_gst_sales", record.get("exact_gross_receipts", 0.0)),
        "bracket_match": bracket_match,
        "has_outstanding_tax_liens": record.get("has_outstanding_gst_liens", record.get("outstanding_liens", False)),
        "e_way_bill_compliance": record.get("e_way_bill_compliance", "COMPLIANT"),
        "attestation_timestamp": time.time()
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

@app.get("/a2a/tasks/{task_id}/artifacts")
async def get_task_artifacts(task_id: str):
    """Retrieve signed artifacts from completed task"""
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return [art.model_dump() for art in task.artifacts]

if __name__ == "__main__":
    uvicorn.run("agents.tax_office_agent:app", host="127.0.0.1", port=PORT, log_level="info")
