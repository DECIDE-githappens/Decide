"""
DECIDE Multi-Agent Governance System - Core Models & Enums
==========================================================
Unified schema models, execution statuses, and domain taxonomy
aligned with DECIDE API Contract v2.2 and the multi-agent architecture.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Literal, Dict, Any, List, Union
from pydantic import BaseModel, Field, field_validator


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
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    AUDIT_FAILED = "AUDIT_FAILED"
    ANOMALY_DETECTED = "ANOMALY_DETECTED"


class AuditVerdict(str, Enum):
    """The authoritative pre-execution governance gate decision rendered by the Auditor."""
    APPROVED = "APPROVED"
    NEEDS_REVISION = "NEEDS_REVISION"
    REJECTED = "REJECTED"
    ESCALATED_TO_HUMAN = "ESCALATED_TO_HUMAN"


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


class RiskLevelEnum(str, Enum):
    """Standard qualitative risk level classification."""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class UrgencyLevel(str, Enum):
    """Standardized urgency levels derived deterministically from the Economist's risk score."""
    IMMEDIATE = "Immediate"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class ActionType(str, Enum):
    """Taxonomy of actionable interventions available to the Advocate Agent."""
    EXECUTIVE_OVERRIDE = "Executive Override"
    RESOURCE_REALLOCATION = "Resource Reallocation"
    VENDOR_ESCALATION = "Vendor Escalation"
    PROCESS_BYPASS = "Process Bypass"
    STAKEHOLDER_ALIGNMENT = "Stakeholder Alignment"
    STANDARD_FOLLOWUP = "Standard Followup"


class SeverityLevel(str, Enum):
    """Standardized severity classification for compliance and policy violations."""
    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class BiasCategory(str, Enum):
    """Categories of bias and fairness anomalies monitored by the Auditor Agent."""
    DEPARTMENT_BIAS = "DEPARTMENT_BIAS"
    VENDOR_DEPRIORITIZATION = "VENDOR_DEPRIORITIZATION"
    ANOMALOUS_PRICING = "ANOMALOUS_PRICING"
    SYSTEMIC_DELAY = "SYSTEMIC_DELAY"
    NONE = "NONE"


class FinancialBreakdown(BaseModel):
    """Sub-components of estimated cumulative loss."""
    revenue_loss: float = Field(default=0.0, ge=0.0)
    SLA_penalty: float = Field(default=0.0, ge=0.0)
    operational_cost: float = Field(default=0.0, ge=0.0)
    customer_churn_cost: float = Field(default=0.0, ge=0.0)


class AdvocateRecommendationItem(BaseModel):
    """Recommendation item matching Advocate output."""
    action: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    reason: str


class DecisionRecord(BaseModel):
    """
    Unified DECIDE Decision Record matching API Contract v2.2 §4.1.
    Single resource updated across the entire multi-agent lifecycle.
    """
    # Core identity & routing
    decision_id: str
    title: str
    department: str
    decision_type: str
    business_unit: str
    priority: str

    # Lifecycle & SLA (Scout / Orchestrator)
    created_date: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_updated: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    current_stage: str = "New"
    current_owner: Optional[str] = None
    next_escalation: Optional[str] = None
    sla_total_hours: int = 72
    elapsed_hours: float = 0.0
    remaining_hours: float = 72.0
    breached: bool = False
    days_pending: int = 0
    delay_reason: str = "None"
    dependencies: List[str] = Field(default_factory=list)

    # Risk & financial modeling (Economist)
    breach_probability: float = 0.0
    risk_score: float = 0.0
    risk_level: str = "Low"
    business_risk: str = "Low"
    compliance_risk: str = "Low"
    reputation_risk: str = "Low"
    prediction_confidence: float = 1.0
    cost_per_day: float = 0.0
    estimated_loss: float = 0.0
    projected_loss_3_days: float = 0.0
    projected_loss_7_days: float = 0.0
    financial_breakdown: Dict[str, float] = Field(
        default_factory=lambda: {
            "revenue_loss": 0.0,
            "SLA_penalty": 0.0,
            "operational_cost": 0.0,
            "customer_churn_cost": 0.0,
        }
    )
    ROI_if_resolved: float = 0.0
    primary_root_cause: str = "None"
    secondary_root_cause: str = "None"

    # Stakeholders & recommendations (Advocate)
    stakeholders: List[Dict[str, str]] = Field(default_factory=list)
    top_3_recommendations: List[Dict[str, Any]] = Field(default_factory=list)
    recommended_action: str = ""
    action_reason: str = ""

    # Resolution (Human-in-the-loop)
    action_taken: Optional[str] = None
    resolved: bool = False
    resolution_time_hours: Optional[float] = None
    actual_loss: float = 0.0
    loss_saved: float = 0.0
    human_override: bool = False
    override_reason: Optional[str] = None

    # Governance (Auditor)
    fairness_flag: bool = False
    audit_notes: str = "Standard approval."
