"""
Accountants' Firm A2A Agent (Port 8003).
Independent certified CPA firm verification agent.
Validates financial turnover, cash flow health, and audit opinions over A2A
without disclosing proprietary corporate ledgers, payroll records, or trade secrets.
"""

from fastapi import FastAPI, Header, HTTPException, Query, BackgroundTasks, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import base64
import time
import asyncio
from typing import Optional, Dict, Any

from common.a2a_models import (
    AgentCard, SkillDefinition, AgentCapabilities, AgentAuthentication,
    A2ATaskRequest, A2ATask, TaskStatus, TaskArtifact, TaskPart, VerificationStatus
)
from common.security import validate_consent_token, sign_payload
from common.external_providers import apply_runtime_config
from common.document_security import analyze_bank_statement_pdf

app = FastAPI(title="Accountants' Firm A2A Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

AGENT_ID = "AccountantsFirm"
PORT = 8003
HOST = "http://localhost:8003"

TASKS: Dict[str, A2ATask] = {}

AGENT_CARD = AgentCard(
    name="Accounting & Certified Bank Records A2A Agent",
    description="Independent banking assurance and CPA audit agent. Validates certified bank statement inflows/credits, average balances, inward cheque bounces, and operating cash flow solvency under zero-knowledge and selective disclosure protocols.",
    version="2.0.0",
    role="Data Holder / Certified Bank Statements & CPA Auditor",
    institution_type="Banking & Certified Accounting Network",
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
        description="Requires standard bearer authorization and applicant consent token for scope 'cpa:bank:statement' or 'cpa:read:turnover'."
    ),
    skills=[
        SkillDefinition(
            id="verify_bank_statement_solvency",
            name="Verify Bank Statement Credits & Cash Flow Solvency",
            description="Attests to certified bank statement credits, average balance, cheque bounces, and operating cash flow without leaking sensitive transaction rows.",
            input_schema={"bank_account_number": "string", "applicant_id": "string", "tax_id": "string"},
            output_schema={"verified_bank_total_credits": "number", "operating_cash_flow": "string", "cpa_opinion": "string", "solvency_confirmed": "boolean"}
        ),
        SkillDefinition(
            id="verify_financial_solvency",
            name="Verify Operating Cash Flow & Audit Opinion",
            description="Attests whether operating cash flow is positive and whether an unqualified audit opinion was rendered.",
            input_schema={"tax_id": "string", "fiscal_year": "integer"},
            output_schema={"operating_cash_flow": "string", "cpa_opinion": "string", "is_solvent": "boolean"}
        )
    ],
    disclosure_policy={
        "disclosed_fields": ["bank_name", "account_number_masked", "account_holder_name", "verified_bank_total_credits", "operating_cash_flow", "cpa_opinion", "solvency_confirmed", "inward_cheque_bounces"],
        "withheld_confidential_fields": ["transaction_level_ledger_entries", "counterparty_account_numbers", "promoter_drawings", "payroll_line_items", "general_ledger"]
    }
)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "agent": AGENT_ID, "timestamp": time.time()}

@app.get("/.well-known/agent.json")
async def get_agent_card():
    """A2A Standard Discovery Endpoint"""
    return AGENT_CARD.model_dump()

async def process_accountant_task(task_id: str):
    await asyncio.sleep(0.3)
    task = TASKS.get(task_id)
    if not task:
        return

    task.status = TaskStatus.WORKING
    task.updated_at = time.time()
    await asyncio.sleep(0.4)

    is_valid_consent, consent_err = validate_consent_token(
        task.consent_token,
        task.applicant_id,
        "cpa:bank:statement"
    )

    if not is_valid_consent:
        task.status = TaskStatus.FAILED
        task.error_message = f"CONSENT_REJECTED: {consent_err}"
        task.updated_at = time.time()
        return

    account_no = (task.parameters.get("bank_account_number") or "").strip()
    tax_id = (task.parameters.get("tax_id") or "").strip()
    doc_b64 = task.parameters.get("document_bytes_b64")
    doc_filename = task.parameters.get("document_filename") or "bank_statement.pdf"
    submitted_bank = task.parameters.get("submitted_bank_record")

    # If raw PDF bytes were dispatched over A2A, execute full document analysis inside Port 8003
    if doc_b64:
        try:
            raw_bytes = base64.b64decode(doc_b64)
            submitted_bank = analyze_bank_statement_pdf(raw_bytes, doc_filename)
        except Exception as exc:
            submitted_bank = {"document_provided": True, "document_integrity_indicators": [f"PDF decode error: {exc}"]}

    if not isinstance(submitted_bank, dict):
        submitted_bank = {"document_provided": False, "account_number": account_no or "NOT_PROVIDED"}

    verification_source = "DOCUMENT_BASED_PDF_ANALYSIS"
    doc_provided = submitted_bank.get("document_provided", True)
    acc_str = (submitted_bank.get("account_number") or account_no or "NOT_PROVIDED").strip()
    total_credits = float(submitted_bank.get("verified_bank_total_credits", 0.0) or 0.0)
    total_debits = float(submitted_bank.get("verified_bank_total_debits", 0.0) or 0.0)
    non_rev = float(submitted_bank.get("non_revenue_credits", 0.0) or 0.0)
    avg_monthly_credits = float(submitted_bank.get("average_monthly_credits", 0.0) or (round(total_credits / 12.0, 2) if total_credits > 0 else 0.0))
    monthly_cf = submitted_bank.get("monthly_cash_flow") or {}
    avg_bal = float(submitted_bank.get("average_bank_balance", 0.0) or 0.0)
    bounces = int(submitted_bank.get("inward_cheque_bounces", 0) or 0)
    cash_flow = submitted_bank.get("operating_cash_flow", "POSITIVE")
    cpa_op = submitted_bank.get("cpa_opinion", "UNQUALIFIED_CLEAN")
    unusual_txs = list(submitted_bank.get("unusual_transactions") or [])
    doc_indicators = list(submitted_bank.get("document_integrity_indicators") or [])

    if not doc_provided:
        ver_status = VerificationStatus.MANUAL_REVIEW.value
    elif cash_flow == "NEGATIVE" and bounces >= 3:
        ver_status = VerificationStatus.FAILED.value
    elif doc_indicators or unusual_txs or total_credits == 0.0:
        ver_status = VerificationStatus.MANUAL_REVIEW.value
    else:
        ver_status = VerificationStatus.DOCUMENT_CHECKED.value

    masked_acc = "NOT_PROVIDED" if acc_str == "NOT_PROVIDED" else (f"XXXX-{acc_str.split('-')[-1]}" if "-" in acc_str else f"XXXX-{acc_str[-4:]}")
    is_solvent = (cash_flow == "POSITIVE" and "CLEAN" in cpa_op and bounces < 3)
    artifact_payload = {
        "bank_name": submitted_bank.get("bank_name", "Commercial Bank"),
        "account_number_masked": masked_acc,
        "account_holder_name": submitted_bank.get("account_holder_name", ""),
        "tax_id_verified": tax_id,
        "cpa_firm": "Document-Based Bank PDF Analyzer (No Bank API Connected)",
        "audit_year": 2025,
        "verified_bank_total_credits": total_credits,
        "verified_bank_total_debits": total_debits,
        "non_revenue_credits": non_rev,
        "average_monthly_credits": avg_monthly_credits,
        "monthly_cash_flow": monthly_cf,
        "audited_gross_turnover": total_credits,
        "average_bank_balance": avg_bal,
        "operating_cash_flow": cash_flow,
        "cpa_opinion": cpa_op,
        "inward_cheque_bounces": bounces,
        "unusual_transactions": unusual_txs,
        "transactions_extracted_count": submitted_bank.get("transactions_extracted_count", 0),
        "document_integrity_indicators": doc_indicators,
        "solvency_confirmed": is_solvent,
        "bank_origin_authenticated": False,
        "verification_method": "Borrower PDF Statement Analysis (No Live Banking/AA API)",
        "verification_source": verification_source,
        "verification_status": ver_status,
        "authenticity_disclaimer": "PDF extraction does not verify bank-origin authenticity; all bank credits are not automatically business revenue.",
        "attestation_timestamp": time.time(),
    }

    signature = sign_payload(AGENT_ID, artifact_payload)

    part = TaskPart(
        content_type="application/json",
        data=artifact_payload
    )

    artifact = TaskArtifact(
        name="Official Bank Statement & Financial Solvency Attestation",
        type="bank_solvency_attestation",
        issuer=AGENT_ID,
        parts=[part],
        signature=signature,
        disclosed_attributes=["bank_name", "account_number_masked", "account_holder_name", "verified_bank_total_credits", "operating_cash_flow", "cpa_opinion", "solvency_confirmed", "inward_cheque_bounces"],
        withheld_attributes=["transaction_level_ledger_entries", "counterparty_account_numbers", "promoter_drawings", "payroll_line_items", "general_ledger"]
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
    background_tasks.add_task(process_accountant_task, task.task_id)
    return task.model_dump()

@app.get("/a2a/tasks/{task_id}")
async def get_task(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task.model_dump()

@app.post("/api/analyze-statement-pdf")
async def analyze_statement_pdf_direct(file: UploadFile = File(...)):
    """Direct document-based bank statement PDF analysis endpoint (no bank API required)."""
    b = await file.read()
    return analyze_bank_statement_pdf(b, file.filename or "bank_statement.pdf")

@app.post("/internal/integrations")
async def update_integrations(payload: Dict[str, Any]):
    """Live runtime sync of Gemini AI credentials from Lender Portal."""
    return apply_runtime_config(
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
    uvicorn.run("agents.accountant_agent:app", host="127.0.0.1", port=PORT, log_level="info")
