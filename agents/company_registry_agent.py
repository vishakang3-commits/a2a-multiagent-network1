"""
Company Registry A2A Agent (Port 8002).
Maintains official Secretary of State corporate registration records and
discloses verified corporate status and standing via A2A Task Artifacts.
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
from common.synthetic_data import COMPANY_REGISTRY_PRIVATE_DATABASE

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

    reg_num = task.parameters.get("msme_udyam_number") or task.parameters.get("registration_number")
    record = COMPANY_REGISTRY_PRIVATE_DATABASE.get(reg_num)

    if not record:
        task.status = TaskStatus.FAILED
        task.error_message = f"NOT_FOUND: MSME Udyam / Registration ID {reg_num} is not present in official registry records"
        task.updated_at = time.time()
        return

    is_active = (record["status"] == "ACTIVE" and record["standing"] == "GOOD_STANDING")

    artifact_payload = {
        "udyam_number_verified": record.get("udyam_number", reg_num),
        "registration_number_verified": reg_num,
        "legal_name": record["legal_name"],
        "registered_legal_name": record["legal_name"],
        "enterprise_type": record.get("enterprise_type", "ENTERPRISE"),
        "major_activity": record.get("major_activity", "GENERAL"),
        "jurisdiction": record.get("state_jurisdiction", record.get("jurisdiction", "India")),
        "state_jurisdiction": record.get("state_jurisdiction", record.get("jurisdiction", "India")),
        "entity_type": record.get("entity_type", f"MSME {record.get('enterprise_type', 'ENTERPRISE')}"),
        "status": record["status"],
        "standing": record["standing"],
        "is_active_and_good_standing": is_active,
        "date_of_incorporation": record.get("date_of_incorporation", record.get("formation_date", "2020-01-01")),
        "formation_date": record.get("date_of_incorporation", record.get("formation_date", "2020-01-01")),
        "attestation_timestamp": time.time()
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

@app.get("/a2a/tasks/{task_id}/artifacts")
async def get_task_artifacts(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return [art.model_dump() for art in task.artifacts]

if __name__ == "__main__":
    uvicorn.run("agents.company_registry_agent:app", host="127.0.0.1", port=PORT, log_level="info")
