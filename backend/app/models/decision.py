from sqlalchemy import Column, String, Float, Integer, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from app.db.database import Base

class DecisionRecord(Base):
    __tablename__ = "decision_records"

    decision_id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    department = Column(String, nullable=False)
    current_stage = Column(String, nullable=False)
    elapsed_hours = Column(Float, nullable=False, default=0.0)
    remaining_hours = Column(Float, nullable=False, default=0.0)
    breached = Column(Boolean, nullable=False, default=False)
    risk_score = Column(Integer, nullable=False, default=0)
    risk_level = Column(String, nullable=False)
    estimated_loss = Column(Float, nullable=False, default=0.0)
    recommended_action = Column(String, nullable=True)
    human_override = Column(Boolean, nullable=False, default=False)
    override_reason = Column(String, nullable=True)
    fairness_flag = Column(Boolean, nullable=False, default=False)
    resolved = Column(Boolean, nullable=False, default=False)
    
    # New fields
    delay_reason = Column(String, nullable=True)
    financial_breakdown = Column(JSONB, nullable=True)
    top_3_recommendations = Column(JSONB, nullable=True)
