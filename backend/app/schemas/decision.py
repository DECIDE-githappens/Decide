from typing import Optional
from pydantic import BaseModel, ConfigDict

class DecisionRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    decision_id: str
    title: str
    department: str
    current_stage: str
    risk_level: str
    recommended_action: str
    estimated_loss: float
    cost_per_day: float
    projected_loss_3_days: float
    projected_loss_7_days: float
    loss_saved: float
    sla_total_hours: float
    elapsed_hours: float
    remaining_hours: float
    human_override: bool = False
    override_reason: Optional[str] = None
    action_taken: Optional[str] = None
    resolved: bool = False
    fairness_flag: bool = False

class DraftActionResponse(BaseModel):
    content: str

class ResolveDecisionRequest(BaseModel):
    action_taken: str
    override_reason: Optional[str] = None
