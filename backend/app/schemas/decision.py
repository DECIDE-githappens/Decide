from pydantic import BaseModel
from typing import List, Optional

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

class DecisionRecordResponse(BaseModel):
    decision_id: str
    title: str
    department: str
    current_stage: str
    elapsed_hours: float
    remaining_hours: float
    breached: bool
    risk_score: int
    risk_level: str
    estimated_loss: float
    recommended_action: Optional[str] = None
    financial_breakdown: Optional[FinancialBreakdown] = None
    top_3_recommendations: Optional[List[AIRecommendation]] = None
    delay_reason: Optional[str] = None

    class Config:
        from_attributes = True
