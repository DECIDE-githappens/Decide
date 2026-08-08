"""
DECIDE Multi-Agent Governance System - Advocate Agent Models
============================================================
Strict Pydantic models for the Advocate Agent. Encapsulates actionable recommendation
structures, urgency level mapping, execution cost and net savings tracking, and
standardized API envelope responses compliant with DECIDE API Contract v2.
"""

from enum import Enum
from typing import Optional, Literal, Dict, Any, List, Union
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


class UrgencyLevel(str, Enum):
    """
    Standardized urgency levels derived deterministically from the Economist's risk score.
    """
    IMMEDIATE = "Immediate"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class ActionType(str, Enum):
    """
    Taxonomy of actionable interventions available to the Advocate Agent.
    """
    EXECUTIVE_OVERRIDE = "Executive Override"
    RESOURCE_REALLOCATION = "Resource Reallocation"
    VENDOR_ESCALATION = "Vendor Escalation"
    PROCESS_BYPASS = "Process Bypass"
    STAKEHOLDER_ALIGNMENT = "Stakeholder Alignment"
    STANDARD_FOLLOWUP = "Standard Followup"


class AdvocateRecommendation(BaseModel):
    """
    A concrete, prioritized, and actionable recommendation to resolve a decision bottleneck.
    """
    recommendation_id: str = Field(
        ..., 
        description="Unique identifier for the recommendation (e.g., 'REC-01', 'REC-02', 'REC-03')"
    )
    action: str = Field(
        ..., 
        min_length=3,
        description="Actionable title of the recommended resolution"
    )
    action_type: ActionType = Field(
        ..., 
        description="Classification of intervention action type"
    )
    confidence_score: float = Field(
        ..., 
        ge=0.0, 
        le=1.0, 
        description="Confidence score between 0.0 and 1.0 in this recommendation's effectiveness"
    )
    reasoning: str = Field(
        ..., 
        description="Clear rationale linking the action to the Economist's primary_root_cause and risk_score"
    )
    target_owner_role: str = Field(
        ..., 
        min_length=2,
        description="Target executive or team role responsible for executing this action (e.g., 'VP of Engineering', 'Procurement Lead')"
    )
    estimated_cost_to_execute: float = Field(
        default=0.0, 
        ge=0.0, 
        description="Direct monetary cost of implementing this recommendation (default 0.0)"
    )
    net_savings: float = Field(
        ..., 
        description="Calculated as (Projected 7-Day Loss) - (Estimated Cost to Execute). May be negative if cost exceeds loss."
    )

    @field_validator("action", "reasoning", "target_owner_role")
    @classmethod
    def validate_non_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace only.")
        return cleaned


class AdvocateDecisionOutput(BaseModel):
    """
    Actionable resolution payload produced exclusively by the Advocate Agent.
    Strictly adheres to the DECIDE API Contract v2.
    """
    stakeholders: List[str] = Field(
        ..., 
        min_length=1,
        description="List of departments or roles that need to be informed or aligned"
    )
    top_3_recommendations: List[AdvocateRecommendation] = Field(
        ..., 
        description="Exactly 3 prioritized concrete recommendations"
    )
    recommended_action: str = Field(
        ..., 
        min_length=5,
        description="Summary of the absolute best path forward"
    )
    overall_urgency: UrgencyLevel = Field(
        ..., 
        description="Overall urgency level mapped deterministically from Economist risk_score"
    )

    @field_validator("top_3_recommendations")
    @classmethod
    def validate_top_3_count(cls, v: List[AdvocateRecommendation]) -> List[AdvocateRecommendation]:
        if len(v) != 3:
            raise ValueError(f"top_3_recommendations must contain exactly 3 recommendations, received {len(v)}.")
        return v


class CandidateRecommendation(BaseModel):
    """
    Candidate recommendation schema generated during LLM structured extraction.
    Used before deterministic Python post-processing (IDs, cost clamping, net savings).
    """
    action: str = Field(..., description="Actionable title of the recommendation")
    action_type: ActionType = Field(..., description="Classification of action type")
    confidence_score: float = Field(
        default=0.90, 
        ge=0.0, 
        le=1.0, 
        description="Confidence score between 0.0 and 1.0"
    )
    reasoning: str = Field(
        ..., 
        description="Rationale linking the action directly to primary root cause and financial risk"
    )
    target_owner_role: str = Field(
        ..., 
        description="Specific executive or operational role responsible for execution"
    )
    estimated_cost_to_execute: float = Field(
        default=0.0, 
        ge=0.0, 
        description="Direct monetary cost to implement this action (0.0 if zero-cost policy change or approval)"
    )


class AdvocateLLMExtractionResult(BaseModel):
    """
    Internal structured schema for direct LLM response parsing by the Advocate Agent.
    """
    stakeholders: List[str] = Field(
        ..., 
        description="Key departments or roles that must be informed, consulted, or aligned"
    )
    recommendations: List[CandidateRecommendation] = Field(
        default_factory=list, 
        description="List of ranked candidate recommendations"
    )
    recommended_action: str = Field(
        ..., 
        description="Executive summary of the single best path forward"
    )
    reasoning: str = Field(
        ..., 
        description="Overall strategic rationale explaining the recommended resolution plan"
    )


class AdvocateAgentResponse(BaseModel):
    """
    Standardized multi-agent envelope response for the Advocate Agent.
    Adheres strictly to the DECIDE API Contract v2 standard envelope format.
    """
    decision_id: Optional[str] = Field(
        None, 
        description="Unique decision identifier, e.g. 'DEC-1015'"
    )
    agent: Literal["Advocate"] = Field(
        "Advocate", 
        description="Agent name identifier"
    )
    status: AgentStatus = Field(
        ..., 
        description="Standard lifecycle execution status (SUCCESS, FAILED, etc.)"
    )
    confidence: Optional[int] = Field(
        None, 
        ge=0, 
        le=100, 
        description="Overall confidence score on a 0-100 integer scale"
    )
    timestamp: Optional[str] = Field(
        None, 
        description="ISO-8601 UTC timestamp of execution"
    )
    reasoning: Optional[str] = Field(
        None, 
        description="Explainability summary of advocate decision recommendations"
    )
    data: Optional[AdvocateDecisionOutput] = Field(
        None, 
        description="Advocate output payload on SUCCESS"
    )
    error: Optional[str] = Field(
        None, 
        description="Error message if execution failed"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "decision_id": "DEC-1015",
                "agent": "Advocate",
                "status": "SUCCESS",
                "confidence": 92,
                "timestamp": "2026-08-05T14:30:00Z",
                "reasoning": "Formulated 3 concrete interventions addressing primary root cause 'Process - Approval Vacation'.",
                "data": {
                    "stakeholders": ["Finance", "Engineering Operations", "VP of Engineering"],
                    "top_3_recommendations": [
                        {
                            "recommendation_id": "REC-01",
                            "action": "Authorize Interim Executive Proxy Approval",
                            "action_type": "Executive Override",
                            "confidence_score": 0.95,
                            "reasoning": "Directly resolves Process - Approval Vacation bottleneck with risk score 8.5 by delegating approval authority to the VP of Engineering.",
                            "target_owner_role": "VP of Engineering",
                            "estimated_cost_to_execute": 0.0,
                            "net_savings": 45200.0
                        },
                        {
                            "recommendation_id": "REC-02",
                            "action": "Temporarily Raise Single-Approver Threshold to $50k",
                            "action_type": "Process Bypass",
                            "confidence_score": 0.88,
                            "reasoning": "Mitigates cumulative loss by bypassing standard 2-party signoff for pre-budgeted items.",
                            "target_owner_role": "Finance Director",
                            "estimated_cost_to_execute": 0.0,
                            "net_savings": 45200.0
                        },
                        {
                            "recommendation_id": "REC-03",
                            "action": "Establish Emergency Delegate Protocol for Future OOO Windows",
                            "action_type": "Standard Followup",
                            "confidence_score": 0.85,
                            "reasoning": "Prevents recurring SLA breaches across future cycles.",
                            "target_owner_role": "Operations Lead",
                            "estimated_cost_to_execute": 500.0,
                            "net_savings": 44700.0
                        }
                    ],
                    "recommended_action": "Execute immediate interim executive proxy approval via VP of Engineering to prevent $45,200 in projected 7-day delay loss.",
                    "overall_urgency": "Immediate"
                },
                "error": None
            }
        }


class AdvocateDecisionInput(BaseModel):
    """
    Standard input payload consumed by the Advocate Agent.
    Accepts decision metadata and the upstream EconomistDecisionOutput.
    """
    decision_id: Optional[str] = Field(None, description="Decision identifier (e.g. 'DEC-1015')")
    title: Optional[str] = Field(None, description="Decision summary title")
    department: Optional[str] = Field(None, description="Owning department")
    decision_type: Optional[str] = Field(None, description="Category of decision")
    business_unit: Optional[str] = Field(None, description="Target business unit")
    priority: Optional[str] = Field(None, description="Priority level (Low, Medium, High, Critical)")
    sla_total_hours: Optional[int] = Field(None, description="Total SLA allotted hours")
    elapsed_hours: Optional[float] = Field(default=0.0, description="Hours elapsed since detection")
    raw_content: Optional[str] = Field(None, description="Original raw text / communication context")
    dependencies: List[str] = Field(default_factory=list, description="Blocking prerequisites or dependencies")
    current_owner: Optional[str] = Field(None, description="Current owner role")
    next_escalation: Optional[str] = Field(None, description="Next escalation role")
    
    # Financial & Risk context from Economist
    breach_probability: Optional[float] = Field(None, ge=0.0, le=1.0)
    risk_score: float = Field(..., ge=0.0, description="Composite risk score computed by Economist")
    risk_level: Optional[str] = Field(None, description="Risk level (Low, Medium, High)")
    business_risk: Optional[str] = Field(None)
    compliance_risk: Optional[str] = Field(None)
    reputation_risk: Optional[str] = Field(None)
    cost_per_day: Optional[float] = Field(None, ge=0.0)
    estimated_loss: Optional[float] = Field(None, ge=0.0)
    projected_loss_3_days: Optional[float] = Field(None, ge=0.0)
    projected_loss_7_days: float = Field(..., description="Projected cumulative loss at 7 days (+168h)")
    ROI_if_resolved: Optional[float] = Field(None)
    primary_root_cause: str = Field(..., description="Leading cause of delay from RootCauseEnum")
    secondary_root_cause: Optional[str] = Field(default="None", description="Secondary contributing cause")
    financial_breakdown: Optional[Dict[str, Optional[float]]] = Field(default_factory=dict)
