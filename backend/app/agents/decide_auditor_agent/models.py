"""
DECIDE Multi-Agent Governance System - Auditor Agent Models
===========================================================
Strict Pydantic v2 models and Enums for the Auditor Agent (Governance & Bias Agent).
Encapsulates real-time pre-execution compliance gates, statistical bias assessments,
human override tracking, governance batch reporting, and standardized DECIDE API Contract v2 envelopes.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Literal, Dict, Any, List, Union
from pydantic import BaseModel, Field, field_validator, model_validator


class BiasCategory(str, Enum):
    """Categories of bias and fairness anomalies monitored by the Auditor Agent."""
    DEPARTMENT_BIAS = "DEPARTMENT_BIAS"
    VENDOR_DEPRIORITIZATION = "VENDOR_DEPRIORITIZATION"
    ANOMALOUS_PRICING = "ANOMALOUS_PRICING"
    SYSTEMIC_DELAY = "SYSTEMIC_DELAY"
    NONE = "NONE"


class SeverityLevel(str, Enum):
    """Standardized severity classification for compliance and policy violations."""
    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AgentStatus(str, Enum):
    """Standard lifecycle and execution status values defined in DECIDE Governance Rulebook."""
    SUCCESS = "SUCCESS"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    AUDIT_FAILED = "AUDIT_FAILED"
    ANOMALY_DETECTED = "ANOMALY_DETECTED"
    FAILED = "FAILED"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEED_MORE_INFORMATION = "NEED_MORE_INFORMATION"
    SKIPPED = "SKIPPED"


class AuditVerdict(str, Enum):
    """The authoritative pre-execution governance gate decision rendered by the Auditor."""
    APPROVED = "APPROVED"
    NEEDS_REVISION = "NEEDS_REVISION"
    REJECTED = "REJECTED"
    ESCALATED_TO_HUMAN = "ESCALATED_TO_HUMAN"


class ComplianceViolation(BaseModel):
    """
    Detailed record of a detected corporate policy, legal, or procedural violation.
    """
    violation_type: str = Field(
        ..., 
        min_length=2,
        description="Type of policy or compliance violation (e.g. 'UNMASKED_PII', 'AUTHORITY_LIMIT_EXCEEDED', 'POLICY_BYPASS_RISK')"
    )
    description: str = Field(
        ..., 
        min_length=3,
        description="Detailed contextual description of the violation"
    )
    severity: SeverityLevel = Field(
        ..., 
        description="Severity level of the compliance violation"
    )

    @field_validator("violation_type", "description")
    @classmethod
    def validate_non_blank(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace only.")
        return cleaned


class BiasAssessment(BaseModel):
    """
    Audit findings regarding fairness, systemic bias, or vendor deprioritization.
    """
    bias_detected: bool = Field(
        ..., 
        description="True if systemic or single-decision bias is detected"
    )
    bias_category: Optional[BiasCategory] = Field(
        default=BiasCategory.NONE, 
        description="Category of detected bias if bias_detected is True"
    )
    explanation: str = Field(
        default="No bias detected.", 
        description="Explainability narrative or statistical evidence justifying the bias assessment"
    )


class HumanOverrideRecord(BaseModel):
    """
    Audit log of a human user overriding an agent's recommendation or decision state.
    """
    override_id: str = Field(
        ..., 
        description="Unique identifier for the override record (e.g. 'OVR-1001')"
    )
    decision_id: str = Field(
        ..., 
        description="Associated decision ID (e.g. 'DEC-1045')"
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), 
        description="UTC timestamp when the override was recorded"
    )
    target_agent: str = Field(
        ..., 
        description="Name of the target agent whose output was modified (e.g. 'Advocate', 'Economist')"
    )
    user_action: str = Field(
        ..., 
        description="Action performed by the human operator (e.g. 'REJECTED_RECOMMENDATION', 'INCREASED_BUDGET')"
    )
    department_id: str = Field(
        ..., 
        description="Owning department or business unit of the decision"
    )


class DepartmentMetric(BaseModel):
    """
    Statistical aggregates for a department during batch governance audits.
    """
    department: str = Field(..., description="Department name")
    decision_count: int = Field(default=0, ge=0, description="Total decisions analyzed for this department")
    mean_priority_score: float = Field(default=0.0, ge=0.0, description="Average priority score (1.0 - 4.0 scale)")
    mean_projected_loss_7_days: float = Field(default=0.0, ge=0.0, description="Mean projected financial loss per decision")
    disparate_impact_ratio: Optional[float] = Field(default=None, description="Disparate Impact ratio compared to baseline")
    bias_flagged: bool = Field(default=False, description="Whether this department breaches the 80% Disparate Impact threshold")


class GovernanceReport(BaseModel):
    """
    Comprehensive C-suite governance report generated during batch analysis.
    """
    report_id: str = Field(
        ..., 
        description="Unique report identifier (e.g. 'GOV-REP-20260806-01')"
    )
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), 
        description="UTC timestamp of report generation"
    )
    fairness_verdict: str = Field(
        ..., 
        description="Authoritative executive fairness verdict (e.g. 'FAIRNESS_COMPLIANT', 'DISPARATE_IMPACT_DETECTED')"
    )
    executive_summary: str = Field(
        ..., 
        description="Executive summary synthesized for board and executive leadership"
    )
    total_decisions_audited: int = Field(default=0, ge=0, description="Total number of decisions in the audit batch")
    total_overrides_analyzed: int = Field(default=0, ge=0, description="Total number of human override records analyzed")
    department_metrics: List[DepartmentMetric] = Field(default_factory=list, description="Granular breakdown by department")
    flagged_anomalies: List[str] = Field(default_factory=list, description="List of flagged systemic anomalies")
    recommendations: List[str] = Field(default_factory=list, description="Governance action recommendations")


class AuditorDecisionOutput(BaseModel):
    """
    Pre-execution governance gate decision payload produced by the Auditor Agent.
    Strictly adheres to DECIDE API Contract v2.
    """
    final_verdict: AuditVerdict = Field(
        ..., 
        description="Governance verdict (APPROVED, NEEDS_REVISION, REJECTED, ESCALATED_TO_HUMAN)"
    )
    compliance_flags: List[ComplianceViolation] = Field(
        default_factory=list, 
        description="List of detected policy or regulatory compliance violations"
    )
    bias_check: BiasAssessment = Field(
        ..., 
        description="Assessment of single-decision fairness and bias"
    )
    audit_rationale: str = Field(
        ..., 
        min_length=3,
        description="Explainability reasoning detailing the justification for the final verdict"
    )


class AuditorLLMExtractionResult(BaseModel):
    """
    Internal structured schema for direct LLM response parsing by the Auditor Agent.
    """
    final_verdict: AuditVerdict = Field(
        default=AuditVerdict.APPROVED,
        description="LLM evaluated verdict"
    )
    compliance_flags: List[ComplianceViolation] = Field(
        default_factory=list,
        description="Extracted compliance violations"
    )
    bias_detected: bool = Field(
        default=False,
        description="Whether single-decision bias was detected"
    )
    bias_category: Optional[BiasCategory] = Field(
        default=BiasCategory.NONE,
        description="Category of detected bias"
    )
    bias_explanation: str = Field(
        default="No bias detected.",
        description="Explanation for bias assessment"
    )
    audit_rationale: str = Field(
        ...,
        description="Detailed audit explainability rationale"
    )
    confidence: int = Field(
        default=90,
        ge=0,
        le=100,
        description="Extraction confidence score (0-100)"
    )


class AuditorAgentResponse(BaseModel):
    """
    Standardized multi-agent envelope response for the Auditor Agent.
    Strictly complies with the DECIDE API Contract v2 specification.
    """
    decision_id: str = Field(
        ..., 
        description="Unique decision identifier, e.g. 'DEC-1015'"
    )
    agent: Literal["Auditor"] = Field(
        "Auditor", 
        description="Agent name identifier"
    )
    status: AgentStatus = Field(
        ..., 
        description="Standard lifecycle execution status (SUCCESS, ANOMALY_DETECTED, LOW_CONFIDENCE, etc.)"
    )
    confidence: int = Field(
        ..., 
        ge=0, 
        le=100, 
        description="Overall confidence score on a 0-100 integer scale"
    )
    timestamp: str = Field(
        ..., 
        description="ISO-8601 UTC timestamp of execution"
    )
    reasoning: Optional[str] = Field(
        None, 
        description="Explainability summary of audit findings"
    )
    data: Optional[AuditorDecisionOutput] = Field(
        None, 
        description="Auditor output payload on successful execution"
    )
    error: Optional[str] = Field(
        None, 
        description="Error message if execution failed"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "decision_id": "DEC-1001",
                "agent": "Auditor",
                "status": "SUCCESS",
                "confidence": 95,
                "timestamp": "2026-08-06T12:00:00Z",
                "reasoning": "Audit verified: No PII detected, executive proxy recommendation complies with delegation policy, no bias detected.",
                "data": {
                    "final_verdict": "APPROVED",
                    "compliance_flags": [],
                    "bias_check": {
                        "bias_detected": False,
                        "bias_category": "NONE",
                        "explanation": "Intervention is proportional to estimated financial loss and complies with VP approval matrix."
                    },
                    "audit_rationale": "Recommended action 'Authorize Interim Executive Proxy Approval' is fully compliant with business continuity protocols."
                },
                "error": None
            }
        }


class AuditorDecisionInput(BaseModel):
    """
    Standard input payload consumed by the Auditor Agent in real-time mode.
    Merges upstream Scout context, Economist financial modeling, and Advocate recommendations.
    """
    decision_id: Optional[str] = Field(None, description="Decision identifier (e.g. 'DEC-1001')")
    title: Optional[str] = Field(None, description="Decision title")
    department: Optional[str] = Field(None, description="Owning department")
    decision_type: Optional[str] = Field(None, description="Decision category")
    business_unit: Optional[str] = Field(None, description="Business unit")
    priority: Optional[str] = Field(None, description="Priority level")
    vendor: Optional[str] = Field(None, description="Referenced vendor or third-party name")
    current_owner: Optional[str] = Field(None, description="Current owner role")
    next_escalation: Optional[str] = Field(None, description="Next escalation role")
    sla_total_hours: Optional[int] = Field(None, description="Total SLA allotted hours")
    elapsed_hours: Optional[float] = Field(default=0.0, description="Elapsed hours")
    raw_content: Optional[str] = Field(None, description="Original raw text / ticket notes")
    dependencies: List[str] = Field(default_factory=list, description="Blocking prerequisites or dependencies")
    
    # Economist modeling
    risk_score: Optional[float] = Field(default=5.0, ge=0.0, description="Composite risk score")
    projected_loss_7_days: Optional[float] = Field(default=0.0, ge=0.0, description="Projected 7-day loss")
    estimated_loss: Optional[float] = Field(default=0.0, ge=0.0, description="Estimated loss")
    primary_root_cause: Optional[str] = Field(default="Process - Indecision", description="Primary root cause")
    
    # Advocate recommendations
    recommended_action: Optional[str] = Field(None, description="Top executive action recommended by Advocate")
    top_3_recommendations: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Top 3 recommendations list")
