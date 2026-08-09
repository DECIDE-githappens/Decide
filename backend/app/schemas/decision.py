from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class DashboardSummaryResponse(BaseModel):
    total_open_decisions: int
    total_estimated_loss_per_day: float
    breached_count: int
    critical_count: int
    avg_decision_age_days: float


class FinancialBreakdown(BaseModel):
    revenue_loss: float
    SLA_penalty: float
    operational_cost: float
    customer_churn_cost: float


class AIRecommendation(BaseModel):
    action: str
    confidence: float
    reason: str


class Stakeholder(BaseModel):
    role: str
    status: str


class DecisionRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    decision_id: str
    title: str
    department: str
    decision_type: Optional[str] = None
    business_unit: Optional[str] = None
    priority: Optional[str] = None
    created_date: Optional[str] = None
    last_updated: Optional[str] = None
    current_stage: str
    current_owner: Optional[str] = None
    next_escalation: Optional[str] = None
    sla_total_hours: float = 0
    elapsed_hours: float
    remaining_hours: float
    breached: bool = False
    days_pending: int = 0
    delay_reason: Optional[str] = None
    dependencies: Optional[List[str]] = None
    breach_probability: Optional[float] = None
    risk_score: Optional[int] = None
    risk_level: Optional[str] = None
    business_risk: Optional[str] = None
    compliance_risk: Optional[str] = None
    reputation_risk: Optional[str] = None
    prediction_confidence: Optional[float] = None
    cost_per_day: Optional[float] = None
    cost_of_delay_per_day: Optional[float] = None
    estimated_loss: Optional[float] = None
    projected_loss_3_days: Optional[float] = None
    projected_loss_7_days: Optional[float] = None
    financial_breakdown: Optional[FinancialBreakdown] = None
    ROI_if_resolved: Optional[float] = None
    primary_root_cause: Optional[str] = None
    secondary_root_cause: Optional[str] = None
    stakeholders: Optional[List[Stakeholder]] = None
    top_3_recommendations: Optional[List[AIRecommendation]] = None
    recommended_action: Optional[str] = None
    action_reason: Optional[str] = None
    action_taken: Optional[str] = None
    resolved: bool = False
    resolution_time_hours: Optional[float] = None
    actual_loss: Optional[float] = None
    loss_saved: Optional[float] = None
    human_override: bool = False
    override_reason: Optional[str] = None
    fairness_flag: Optional[bool] = None
    audit_notes: Optional[str] = None


class DraftActionResponse(BaseModel):
    content: str


class ResolveDecisionRequest(BaseModel):
    action_taken: str
    override_reason: Optional[str] = None
