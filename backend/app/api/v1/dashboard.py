from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.db.database import get_db
from app.models.decision import DecisionRecord
from app.schemas.decision import DashboardSummaryResponse

router = APIRouter()

@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(db: Session = Depends(get_db)):
    # total_open_decisions
    total_open_decisions = db.query(func.count(DecisionRecord.decision_id)).filter(
        DecisionRecord.resolved == False
    ).scalar() or 0

    # total_estimated_loss_per_day
    total_estimated_loss = db.query(func.sum(DecisionRecord.estimated_loss)).filter(
        DecisionRecord.resolved == False
    ).scalar() or 0.0

    # breached_count
    breached_count = db.query(func.count(DecisionRecord.decision_id)).filter(
        DecisionRecord.resolved == False,
        DecisionRecord.breached == True
    ).scalar() or 0

    # critical_count
    critical_count = db.query(func.count(DecisionRecord.decision_id)).filter(
        DecisionRecord.resolved == False,
        DecisionRecord.risk_level == "Critical"
    ).scalar() or 0

    # avg_decision_age_days
    avg_age_hours = db.query(func.avg(DecisionRecord.elapsed_hours)).filter(
        DecisionRecord.resolved == False
    ).scalar() or 0.0
    avg_decision_age_days = round(avg_age_hours / 24, 1)

    return DashboardSummaryResponse(
        total_open_decisions=total_open_decisions,
        total_estimated_loss_per_day=total_estimated_loss,
        breached_count=breached_count,
        critical_count=critical_count,
        avg_decision_age_days=avg_decision_age_days
    )
