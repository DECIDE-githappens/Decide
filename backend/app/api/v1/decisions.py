from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.decision import DecisionRecord
from app.schemas.decision import (
    DecisionRecordResponse,
    DraftActionResponse,
    ResolveDecisionRequest,
)

router = APIRouter()


@router.get("/", response_model=List[DecisionRecordResponse])
def get_decisions(
    resolved: Optional[bool] = Query(None),
    human_override: Optional[bool] = Query(None),
    fairness_flag: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(DecisionRecord)

    if resolved is None:
        query = query.filter(DecisionRecord.resolved == False)
    else:
        query = query.filter(DecisionRecord.resolved == resolved)

    if human_override is not None:
        query = query.filter(DecisionRecord.human_override == human_override)

    if fairness_flag is not None:
        query = query.filter(DecisionRecord.fairness_flag == fairness_flag)

    return query.order_by(DecisionRecord.risk_score.desc()).all()


@router.get("/{decision_id}", response_model=DecisionRecordResponse)
def get_decision(decision_id: str, db: Session = Depends(get_db)):
    decision = (
        db.query(DecisionRecord)
        .filter(DecisionRecord.decision_id == decision_id)
        .first()
    )
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision with id '{decision_id}' not found",
        )
    return decision


@router.post("/{decision_id}/draft-action", response_model=DraftActionResponse)
def generate_draft_action(decision_id: str, db: Session = Depends(get_db)):
    decision = (
        db.query(DecisionRecord)
        .filter(DecisionRecord.decision_id == decision_id)
        .first()
    )
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision with id '{decision_id}' not found",
        )
    return DraftActionResponse(content="Subject: Urgent Escalation required for...")


@router.post("/{decision_id}/resolve", response_model=DecisionRecordResponse)
def resolve_decision(
    decision_id: str,
    payload: ResolveDecisionRequest,
    db: Session = Depends(get_db),
):
    decision = (
        db.query(DecisionRecord)
        .filter(DecisionRecord.decision_id == decision_id)
        .first()
    )
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision with id '{decision_id}' not found",
        )

    if decision.resolved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Decision '{decision_id}' is already resolved.",
        )

    human_override = payload.action_taken != decision.recommended_action

    if human_override:
        if not payload.override_reason or not payload.override_reason.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Override reason is required when action taken differs from recommended action.",
            )

    decision.action_taken = payload.action_taken
    decision.human_override = human_override
    decision.override_reason = payload.override_reason if human_override else None
    decision.resolved = True
    decision.current_stage = "Completed"
    decision.current_owner = None
    decision.next_escalation = None

    db.commit()
    db.refresh(decision)

    return decision
