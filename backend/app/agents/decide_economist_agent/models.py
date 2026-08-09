"""
DECIDE Multi-Agent Governance System - Economist Agent Models
=============================================================
Strict Pydantic models for the Economist Agent. Encapsulates continuous loss modeling,
SLA breach probability, financial breakdown sub-components, and strict root cause taxonomy
aligned with the DECIDE API Contract v2.2.
"""

from enum import Enum
from typing import Optional, Literal, Dict, Any, List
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


class RiskLevelEnum(str, Enum):
    """Standard qualitative risk level classification."""
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class RootCauseEnum(str, Enum):
    """
    Strict taxonomy of observed root causes from the DECIDE dataset.
    Prevents database fragmentation and ensures standardized analytics.
    """
    PROCESS_APPROVAL_VACATION = "Process - Approval Vacation"
    PROCESS_RESOURCE_BOTTLENECK = "Process - Resource Bottleneck"
    PROCESS_COMMITTEE_DEADLOCK = "Process - Committee Deadlock"
    PROCESS_LOW_PRIORITIZATION = "Process - Low Prioritization"
    PROCESS_NEGOTIATION_STALLED = "Process - Negotiation Stalled"
    PROCESS_INDECISION = "Process - Indecision"
    PROCESS_INVESTIGATION = "Process - Investigation"
    VENDOR_UNRESPONSIVE = "Vendor - Unresponsive"
    VENDOR_CREATIVE_DELAY = "Vendor - Creative Delay"
    TECHNICAL_SYSTEM_OUTAGE = "Technical - System Outage"
    TECHNICAL_DATA_CORRUPTION = "Technical - Data Corruption"
    TECHNICAL_ZERO_DAY_EXPLOIT = "Technical - Zero Day Exploit"
    TECHNICAL_INVESTIGATION = "Technical - Investigation"
    EXTERNAL_REGULATORY_DELAY = "External - Regulatory Delay"
    EXTERNAL_LEGAL_REVIEW_DELAY = "External - Legal Review Delay"
    EXTERNAL_THIRD_PARTY_UNRESPONSIVE = "External - Third Party Unresponsive"
    EXTERNAL_SUPPLY_CHAIN_DELAY = "External - Supply Chain Delay"
    DATA_MISSING_DOCUMENTATION = "Data - Missing Documentation"
    DATA_CONFLICTING_BENCHMARKS = "Data - Conflicting Benchmarks"
    COMPLIANCE_EQUITY_REVIEW = "Compliance - Equity Review"
    NONE = "None"


class FinancialBreakdown(BaseModel):
    """
    Sub-components of estimated cumulative loss.
    All monetary fields are plain decimal numbers without currency symbols.
    """
    revenue_loss: float = Field(
        default=0.0, 
        ge=0.0, 
        description="Direct loss in top-line revenue resulting from delayed decision."
    )
    SLA_penalty: float = Field(
        default=0.0, 
        ge=0.0, 
        description="Direct contract penalties or regulatory fines incurred."
    )
    operational_cost: float = Field(
        default=0.0, 
        ge=0.0, 
        description="Engineering, idle resources, or triage overhead during the delay."
    )
    customer_churn_cost: float = Field(
        default=0.0, 
        ge=0.0, 
        description="Financial impact of impacted customers or churn risk."
    )


class EconomistDecisionOutput(BaseModel):
    """
    Risk & Financial Modeling output schema produced by the Economist Agent.
    Strictly matches DECIDE API Contract v2.2 §4.1 / §4.4 (PATCH /v1/decisions/{decision_id}).
    """
    breach_probability: float = Field(
        ..., 
        ge=0.0, 
        le=1.0, 
        description="0–1 probability the SLA will be breached."
    )
    risk_score: float = Field(
        ..., 
        ge=0.0, 
        description="Composite risk score (e.g. 0–10 or 0-100 scale)."
    )
    risk_level: RiskLevelEnum = Field(
        ..., 
        description="Overall composite risk classification (Low, Medium, High)."
    )
    business_risk: RiskLevelEnum = Field(
        ..., 
        description="Disruption risk to business operations (Low, Medium, High)."
    )
    compliance_risk: RiskLevelEnum = Field(
        ..., 
        description="Regulatory or compliance violation risk (Low, Medium, High)."
    )
    reputation_risk: RiskLevelEnum = Field(
        ..., 
        description="Brand and reputational risk (Low, Medium, High)."
    )
    prediction_confidence: float = Field(
        ..., 
        ge=0.0, 
        le=1.0, 
        description="0–1 confidence in the risk/loss model's output."
    )
    cost_per_day: float = Field(
        ..., 
        ge=0.0, 
        description="Marginal financial cost of one more day of delay."
    )
    cost_of_delay_per_day: float = Field(
        ..., 
        ge=0.0, 
        description="The additional financial exposure incurred for each additional day the decision remains unresolved."
    )
    estimated_loss: float = Field(
        ..., 
        ge=0.0, 
        description="Estimated cumulative loss at current elapsed time."
    )
    projected_loss_3_days: float = Field(
        ..., 
        ge=0.0, 
        description="Projected cumulative loss if unresolved in 3 days (+72h)."
    )
    projected_loss_7_days: float = Field(
        ..., 
        ge=0.0, 
        description="Projected cumulative loss if unresolved in 7 days (+168h)."
    )
    financial_breakdown: FinancialBreakdown = Field(
        ..., 
        description="Granular financial loss breakdown dictionary."
    )
    ROI_if_resolved: float = Field(
        ..., 
        description="Estimated return on investment or avoided loss if resolved now."
    )
    primary_root_cause: RootCauseEnum = Field(
        ..., 
        description="Leading cause of delay strictly from RootCauseEnum taxonomy."
    )
    secondary_root_cause: RootCauseEnum = Field(
        default=RootCauseEnum.NONE, 
        description="Secondary contributing cause strictly from RootCauseEnum taxonomy."
    )


class EconomistLLMExtractionResult(BaseModel):
    """
    Internal structured schema for direct LLM response parsing by Economist.
    Extracts qualitative risk assignments, strict root cause taxonomy, and explicit base costs.
    """
    explicit_base_cost: Optional[float] = Field(
        None, 
        ge=0.0, 
        description="Explicit deal size, budget amount, or contract value stated in text (e.g. 150000.0). None if not mentioned."
    )
    revenue_loss_share: Optional[float] = Field(
        None, 
        description="Optional revenue loss share ratio or amount extracted from context."
    )
    sla_penalty_amount: Optional[float] = Field(
        None, 
        description="Optional SLA penalty fine or amount extracted from context."
    )
    primary_root_cause: RootCauseEnum = Field(
        ..., 
        description="Primary cause strictly selected from RootCauseEnum."
    )
    secondary_root_cause: RootCauseEnum = Field(
        default=RootCauseEnum.NONE, 
        description="Secondary contributing cause strictly selected from RootCauseEnum."
    )
    root_cause_detail: Optional[str] = Field(
        None, 
        description="Unstructured context, friction details, or nuance explaining root causes."
    )
    business_risk: RiskLevelEnum = Field(
        ..., 
        description="Qualitative business risk level (Low, Medium, High)."
    )
    compliance_risk: RiskLevelEnum = Field(
        ..., 
        description="Qualitative compliance risk level (Low, Medium, High)."
    )
    reputation_risk: RiskLevelEnum = Field(
        ..., 
        description="Qualitative reputation risk level (Low, Medium, High)."
    )
    prediction_confidence: float = Field(
        0.95, 
        ge=0.0, 
        le=1.0, 
        description="Extraction and model confidence score between 0.0 and 1.0."
    )
    reasoning: str = Field(
        ..., 
        description="Explainability chain detailing root cause and risk factor assignment."
    )


class DecisionRecordInput(BaseModel):
    """
    Incoming decision state received by Economist from Orchestrator or Scout.
    """
    decision_id: str = Field(..., description="Decision identifier (e.g. 'DEC-1015')")
    title: str = Field(..., description="Decision summary title")
    department: str = Field(..., description="Owning department")
    decision_type: str = Field(..., description="Category of decision")
    business_unit: str = Field(..., description="Target business unit")
    priority: str = Field(..., description="Priority level (Low, Medium, High, Critical)")
    sla_total_hours: int = Field(..., gt=0, description="Total SLA allotted hours")
    elapsed_hours: float = Field(default=0.0, ge=0.0, description="Hours elapsed since detection")
    raw_content: Optional[str] = Field(None, description="Original raw text / communication context")
    dependencies: List[str] = Field(default_factory=list, description="Blocking prerequisites or dependencies")
    current_owner: Optional[str] = Field(None, description="Current owner role")
    next_escalation: Optional[str] = Field(None, description="Next escalation role")
    primary_root_cause: Optional[str] = Field(None, description="Existing root cause from upstream")
    secondary_root_cause: Optional[str] = Field(None, description="Existing secondary root cause from upstream")
    business_risk: Optional[str] = Field(None, description="Existing business risk")
    compliance_risk: Optional[str] = Field(None, description="Existing compliance risk")
    reputation_risk: Optional[str] = Field(None, description="Existing reputation risk")
    explicit_base_cost: Optional[float] = Field(None, description="Existing explicit base cost")


class EconomistAgentResponse(BaseModel):
    """
    Standardized multi-agent envelope response for the Economist Agent.
    """
    decision_id: str = Field(..., description="Decision identifier, e.g. 'DEC-1015'")
    agent: Literal["Economist"] = Field("Economist", description="Agent name identifier")
    status: AgentStatus = Field(..., description="Execution status (SUCCESS, FAILED, etc.)")
    confidence: int = Field(..., ge=0, le=100, description="Confidence score on 0-100 integer scale")
    timestamp: str = Field(..., description="ISO-8601 UTC timestamp of execution")
    reasoning: str = Field(..., description="Explainability narrative detailing pricing rationale and root cause")
    output: Optional[EconomistDecisionOutput] = Field(
        None, 
        description="Risk and financial modeling payload for PATCH /v1/decisions/{decision_id}"
    )
