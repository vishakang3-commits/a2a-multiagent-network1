"""
Accountants' Firm A2A Agent (Port 8003).
Independent certified CPA firm verification agent.
Validates financial turnover, cash flow health, and audit opinions over A2A
without disclosing proprietary corporate ledgers, payroll records, or trade secrets.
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
from common.synthetic_data import ACCOUNTANT_FIRM_PRIVATE_DATABASE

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

    account_no = task.parameters.get("bank_account_number")
    tax_id = task.parameters.get("tax_id")
    record = None
    if account_no and account_no in ACCOUNTANT_FIRM_PRIVATE_DATABASE:
        record = ACCOUNTANT_FIRM_PRIVATE_DATABASE[account_no]
    elif tax_id and tax_id in ACCOUNTANT_FIRM_PRIVATE_DATABASE:
        record = ACCOUNTANT_FIRM_PRIVATE_DATABASE[tax_id]

    if not record:
        task.status = TaskStatus.FAILED
        task.error_message = f"NOT_FOUND: No registered bank statement or certified CPA records on file for {account_no or tax_id}"
        task.updated_at = time.time()
        return

    is_solvent = (record["operating_cash_flow"] == "POSITIVE" and "CLEAN" in record["cpa_opinion"])
    acc_str = record.get("account_number", account_no or "XXXX-BANK")
    masked_acc = f"XXXX-{acc_str.split('-')[-1]}" if "-" in acc_str else f"XXXX-{acc_str[-4:]}"

    artifact_payload = {
        "bank_name": record.get("bank_name", "Commercial Banking Network"),
        "account_number_masked": masked_acc,
        "account_holder_name": record.get("account_holder_name", record.get("client_name", "")),
        "tax_id_verified": tax_id,
        "cpa_firm": record.get("cpa_firm", "Independent Audit Group"),
        "audit_year": record.get("audit_year", 2025),
        "verified_bank_total_credits": record.get("verified_bank_total_credits", record.get("audited_gross_turnover", 0.0)),
        "audited_gross_turnover": record.get("audited_gross_turnover", record.get("verified_bank_total_credits", 0.0)),
        "average_bank_balance": record.get("average_bank_balance", 0.0),
        "operating_cash_flow": record["operating_cash_flow"],
        "cpa_opinion": record["cpa_opinion"],
        "inward_cheque_bounces": record.get("inward_cheque_bounces", 0),
        "solvency_confirmed": is_solvent,
        "attestation_timestamp": time.time()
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

@app.get("/a2a/tasks/{task_id}/artifacts")
async def get_task_artifacts(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return [art.model_dump() for art in task.artifacts]

if __name__ == "__main__":
    uvicorn.run("agents.accountant_agent:app", host="127.0.0.1", port=PORT, log_level="info")
