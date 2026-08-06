from sqlalchemy import Column, String, Float, Boolean
from backend.app.db.database import Base

class DecisionModel(Base):
    __tablename__ = "decisions"

    decision_id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    department = Column(String, nullable=False)
    current_stage = Column(String, nullable=False)
    risk_level = Column(String, nullable=False)
    recommended_action = Column(String, nullable=False)
    estimated_loss = Column(Float, nullable=False, default=0.0)
    cost_per_day = Column(Float, nullable=False, default=0.0)
    projected_loss_3_days = Column(Float, nullable=False, default=0.0)
    projected_loss_7_days = Column(Float, nullable=False, default=0.0)
    loss_saved = Column(Float, nullable=False, default=0.0)
    sla_total_hours = Column(Float, nullable=False, default=0.0)
    elapsed_hours = Column(Float, nullable=False, default=0.0)
    remaining_hours = Column(Float, nullable=False, default=0.0)
    human_override = Column(Boolean, default=False, nullable=False)
    override_reason = Column(String, nullable=True)
    action_taken = Column(String, nullable=True)
    resolved = Column(Boolean, default=False, nullable=False)
    fairness_flag = Column(Boolean, default=False, nullable=False)
