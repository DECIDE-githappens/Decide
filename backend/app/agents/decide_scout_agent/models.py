"""
DECIDE Multi-Agent Governance System - Scout Agent Models
=========================================================
Strict Pydantic models for data validation, LLM structured extraction, 
and standardized API envelope responses adhering to DECIDE API v1/v2 contracts.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, field_validator, model_validator


class AgentStatus(str, Enum):
    """Standard lifecycle and execution status values defined in DECIDE Governance Rulebook."""
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEED_MORE_INFORMATION = "NEED_MORE_INFORMATION"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    SKIPPED = "SKIPPED"


class PriorityLevel(str, Enum):
    """Observed priority classifications from DECIDE dataset."""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class DepartmentEnum(str, Enum):
    """Core departmental taxonomy in DECIDE."""
    FINANCE = "Finance"
    PROCUREMENT = "Procurement"
    HR = "HR"
    IT = "IT"
    OPERATIONS = "Operations"
    SALES = "Sales"
    MARKETING = "Marketing"
    LEGAL = "Legal"
    OTHER = "Other"


class DecisionTypeEnum(str, Enum):
    """Observed business decision types from DECIDE data dictionary."""
    BUDGET_APPROVAL = "Budget Approval"
    VENDOR_SELECTION = "Vendor Selection"
    POLICY_CHANGE = "Policy Change"
    PROCESS_CHANGE = "Process Change"
    CONTRACT_REVIEW = "Contract Review"
    TOOL_ADOPTION = "Tool Adoption"
    COMPLIANCE_AUDIT = "Compliance Audit"
    CAMPAIGN_LAUNCH = "Campaign Launch"
    HIRING = "Hiring"
    OTHER = "Other"


class SourceSystemType(str, Enum):
    """Connected systems monitored by Scout."""
    EMAIL = "email"
    ERP = "erp"
    CRM = "crm"
    TICKETING = "ticketing"


class SourceMetadata(BaseModel):
    """Metadata regarding the source communication or event."""
    connector_id: Optional[str] = Field(None, description="Identifier of the connector, e.g. 'conn_email01'")
    system_type: SourceSystemType = Field(SourceSystemType.EMAIL, description="Source system type")
    external_reference_id: Optional[str] = Field(None, description="External ticket ID, thread ID, or ERP PO number")
    sender: Optional[str] = Field(None, description="Sender name, role, or email (masked during processing)")
    timestamp: Optional[datetime] = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp of source message")


class RawIngestionRecord(BaseModel):
    """Raw ingestion payload received by Scout from Orchestrator or Connector."""
    decision_id: Optional[str] = Field(None, description="Optional existing decision ID (e.g., 'DEC-1045')")
    raw_content: str = Field(..., min_length=1, description="Raw unstructured text from email, ticket, or ERP log")
    metadata: SourceMetadata = Field(default_factory=SourceMetadata, description="Contextual connector metadata")


class ScoutDecisionOutput(BaseModel):
    """
    Structured context extracted exclusively by the Scout Agent.
    Strictly aligns with API Contract v2.2 §4.1 Core Identity & Lifecycle SLA fields for POST /v1/decisions.
    """
    title: str = Field(
        ..., 
        description="Short human-readable summary of the decision, e.g., 'Monthly Expense Report Batch 44'"
    )
    department: DepartmentEnum = Field(
        ..., 
        description="Owning department (Finance, Procurement, HR, IT, Operations, Sales, Marketing, Legal)"
    )
    decision_type: DecisionTypeEnum = Field(
        ..., 
        description="Category of decision (Budget Approval, Vendor Selection, Contract Review, Policy Change, etc.)"
    )
    business_unit: str = Field(
        ..., 
        description="Target business unit (e.g., Cloud Ops, Supply Chain, InfoSec, B2C, Corporate, etc.)"
    )
    priority: PriorityLevel = Field(
        ..., 
        description="Priority level based on urgency indicators and impact (Low, Medium, High, Critical)"
    )
    current_owner: Optional[str] = Field(
        None, 
        description="Business role currently responsible (e.g., 'Manager', 'Analyst', 'Senior Manager', 'VP')"
    )
    next_escalation: Optional[str] = Field(
        None, 
        description="Business role this decision escalates to if unresolved (e.g., 'Senior Manager', 'Director', 'VP', 'None')"
    )
    sla_total_hours: int = Field(
        ..., 
        gt=0,
        description="Total hours allotted by SLA for this decision type (e.g., 24, 48, 72, 96, 120, 168)"
    )
    dependencies: List[str] = Field(
        default_factory=list, 
        description="List of blocking prerequisites, teams, or systems (e.g., ['InfoSec Review', 'Finance Approval'])"
    )

    @field_validator("department", mode="before")
    @classmethod
    def normalize_department(cls, v: Any) -> Any:
        if isinstance(v, str):
            cleaned = v.strip().title()
            if cleaned.upper() in ("HR", "IT"):
                return cleaned.upper()
            return cleaned
        return v

    @field_validator("decision_type", mode="before")
    @classmethod
    def normalize_decision_type(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.strip().title()
        return v

    @field_validator("priority", mode="before")
    @classmethod
    def normalize_priority(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.strip().title()
        return v

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Decision title cannot be blank.")
        return cleaned


class ScoutLLMExtractionResult(BaseModel):
    """
    Internal structured schema for direct LLM response parsing.
    Encapsulates detection confidence, reasoning, and whether additional info is required.
    Holds internal reasoning arrays (detected_issues, urgency_indicators) without exposing them on the API contract.
    """
    has_unresolved_decision: bool = Field(
        ..., 
        description="True if an actionable, unresolved business decision was detected in the text."
    )
    needs_more_information: bool = Field(
        False, 
        description="True if key information required to formulate the decision record is missing or ambiguous."
    )
    missing_information_details: List[str] = Field(
        default_factory=list, 
        description="List of missing required fields or clarifying questions if needs_more_information is True."
    )
    confidence: int = Field(
        ..., 
        ge=0, 
        le=100, 
        description="Extraction confidence score between 0 and 100 based on clarity of facts."
    )
    reasoning: str = Field(
        ..., 
        description="Detailed evidence and explanation of how fields were extracted without hallucination."
    )
    detected_issues: List[str] = Field(
        default_factory=list, 
        description="Specific bottlenecks or blockers detected in unstructured context for internal reasoning."
    )
    urgency_indicators: List[str] = Field(
        default_factory=list, 
        description="Explicit signals of time sensitivity for internal reasoning."
    )
    extracted_data: Optional[ScoutDecisionOutput] = Field(
        None, 
        description="Extracted decision data if has_unresolved_decision is True and needs_more_information is False."
    )

    @model_validator(mode="after")
    def check_consistency(self) -> "ScoutLLMExtractionResult":
        if self.has_unresolved_decision and not self.needs_more_information:
            if self.extracted_data is None:
                raise ValueError("extracted_data is required when an unresolved decision is confirmed.")
        return self


class ScoutAgentResponse(BaseModel):
    """
    The standardized Orchestrator output wrapper contract.
    Must strictly adhere to Section 3 of the DECIDE specification.
    """
    decision_id: str = Field(..., description="Unique decision ID, e.g., 'DEC-1015' or generated identifier")
    agent: Literal["Scout"] = Field("Scout", description="Agent name identifier")
    status: AgentStatus = Field(..., description="Execution status (SUCCESS, NEED_MORE_INFORMATION, FAILED)")
    confidence: int = Field(..., ge=0, le=100, description="Overall confidence score (0-100)")
    timestamp: str = Field(..., description="ISO-8601 UTC timestamp of execution")
    reasoning: str = Field(..., description="Plain-language explanation of findings, missing info, or error trace")
    output: Optional[ScoutDecisionOutput] = Field(
        None, 
        description="Extracted decision data (populated on SUCCESS, None on FAILED/NEED_MORE_INFORMATION)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "decision_id": "DEC-1015",
                "agent": "Scout",
                "status": "SUCCESS",
                "confidence": 92,
                "timestamp": "2026-08-03T14:15:37Z",
                "reasoning": "Detected pending Budget Approval for Finance department with SLA 72h. Impatient vendor urgency signal found.",
                "output": {
                    "title": "Monthly Expense Report Batch 44",
                    "department": "Finance",
                    "decision_type": "Budget Approval",
                    "business_unit": "Corporate",
                    "priority": "Low",
                    "current_owner": "Manager",
                    "next_escalation": "Senior Manager",
                    "sla_total_hours": 72,
                    "dependencies": [],
                    "detected_issues": ["Pending policy check"],
                    "urgency_indicators": ["Submission deadline tomorrow"]
                }
            }
        }
