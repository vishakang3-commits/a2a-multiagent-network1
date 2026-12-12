"""
Standard A2A (Agent-to-Agent) Protocol Data Models.
Compliant with A2A standard for discovery, task lifecycle, and task artifacts.
"""

from enum import Enum
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import time
import uuid

class TaskStatus(str, Enum):
    SUBMITTED = "submitted"
    WORKING = "working"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


class VerificationStatus(str, Enum):
    """Standardized verification outcome levels across all agents."""
    LIVE_VERIFIED = "LIVE_VERIFIED"
    SANDBOX_VERIFIED = "SANDBOX_VERIFIED"
    DOCUMENT_CHECKED = "DOCUMENT_CHECKED"
    MANUAL_REVIEW = "MANUAL_REVIEW"
    FAILED = "FAILED"
    UNAVAILABLE = "UNAVAILABLE"

class SkillDefinition(BaseModel):
    id: str
    name: str
    description: str
    input_schema: Dict[str, Any] = Field(default_factory=dict)
    output_schema: Dict[str, Any] = Field(default_factory=dict)

class AgentCapabilities(BaseModel):
    streaming: bool = False
    push_notifications: bool = False
    supported_content_types: List[str] = Field(default_factory=lambda: ["application/json"])

class AgentAuthentication(BaseModel):
    type: str = "bearer_token"
    required_headers: List[str] = Field(default_factory=lambda: ["Authorization", "X-A2A-Consent-Token"])
    description: str = "Requires valid bearer token and applicant cryptographic consent token."

class AgentCard(BaseModel):
    name: str
    description: str
    version: str = "1.0.0"
    role: str
    institution_type: str
    endpoints: Dict[str, str] = Field(default_factory=dict)
    capabilities: AgentCapabilities = Field(default_factory=AgentCapabilities)
    skills: List[SkillDefinition] = Field(default_factory=list)
    authentication: AgentAuthentication = Field(default_factory=AgentAuthentication)
    disclosure_policy: Dict[str, Any] = Field(default_factory=dict)

class TaskPart(BaseModel):
    part_id: str = Field(default_factory=lambda: f"prt-{uuid.uuid4().hex[:8]}")
    content_type: str = "application/json"
    data: Dict[str, Any]

class TaskArtifact(BaseModel):
    artifact_id: str = Field(default_factory=lambda: f"art-{uuid.uuid4().hex[:8]}")
    name: str
    type: str = "verification_attestation"
    issuer: str
    created_at: float = Field(default_factory=time.time)
    parts: List[TaskPart] = Field(default_factory=list)
    signature: str = ""
    disclosed_attributes: List[str] = Field(default_factory=list)
    withheld_attributes: List[str] = Field(default_factory=list)

class A2ATaskRequest(BaseModel):
    client_id: str
    target_agent: str
    skill_id: str
    applicant_id: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    consent_token: str

class A2ATask(BaseModel):
    task_id: str = Field(default_factory=lambda: f"tsk-{uuid.uuid4().hex[:10]}")
    client_id: str
    target_agent: str
    skill_id: str
    applicant_id: str
    status: TaskStatus = TaskStatus.SUBMITTED
    parameters: Dict[str, Any] = Field(default_factory=dict)
    consent_token: str
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
    artifacts: List[TaskArtifact] = Field(default_factory=list)
    error_message: Optional[str] = None
    execution_latency_ms: Optional[float] = None
