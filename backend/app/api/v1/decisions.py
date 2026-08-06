from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from app.db.database import get_db
from app.models.decision import DecisionRecord
from app.schemas.decision import DecisionRecordResponse

router = APIRouter()

@router.get("/", response_model=List[DecisionRecordResponse])
def get_decisions(db: Session = Depends(get_db)):
    decisions = db.query(DecisionRecord).filter(
        DecisionRecord.resolved == False
    ).order_by(DecisionRecord.risk_score.desc()).all()
    return decisions
