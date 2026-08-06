from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from backend.app.db.database import get_db
from backend.app.models.decision import DecisionModel
from backend.app.schemas.decision import (
    DecisionRecord,
    DraftActionResponse,
    ResolveDecisionRequest,
)

router = APIRouter(prefix="/v1/decisions", tags=["Decisions"])

@router.get("", response_model=List[DecisionRecord])
@router.get("/", response_model=List[DecisionRecord])
def get_decisions(
    resolved: Optional[bool] = Query(None),
    human_override: Optional[bool] = Query(None),
    fairness_flag: Optional[bool] = Query(None),
    db: Session = Depends(get_db)
):
    query = db.query(DecisionModel)
    if resolved is None:
        query = query.filter(DecisionModel.resolved == False)
    else:
        query = query.filter(DecisionModel.resolved == resolved)

    if human_override is not None:
        query = query.filter(DecisionModel.human_override == human_override)

    if fairness_flag is not None:
        query = query.filter(DecisionModel.fairness_flag == fairness_flag)

    return query.all()


@router.get("/{decision_id}", response_model=DecisionRecord)
def get_decision(decision_id: str, db: Session = Depends(get_db)):
    decision = db.query(DecisionModel).filter(DecisionModel.decision_id == decision_id).first()
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision with id '{decision_id}' not found"
        )
    return decision

@router.post("/{decision_id}/draft-action", response_model=DraftActionResponse)
def generate_draft_action(decision_id: str, db: Session = Depends(get_db)):
    decision = db.query(DecisionModel).filter(DecisionModel.decision_id == decision_id).first()
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision with id '{decision_id}' not found"
        )
    return DraftActionResponse(content="Subject: Urgent Escalation required for...")

@router.post("/{decision_id}/resolve", response_model=DecisionRecord)
def resolve_decision(
    decision_id: str,
    payload: ResolveDecisionRequest,
    db: Session = Depends(get_db)
):
    decision = db.query(DecisionModel).filter(DecisionModel.decision_id == decision_id).first()
    if not decision:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision with id '{decision_id}' not found"
        )

    # Exact string comparison
    if payload.action_taken == decision.recommended_action:
        human_override = False
    else:
        human_override = True

    # Override validation
    if human_override:
        if not payload.override_reason or not payload.override_reason.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Override reason is required when action taken differs from recommended action."
            )

    decision.action_taken = payload.action_taken
    decision.human_override = human_override
    decision.override_reason = payload.override_reason if human_override else None
    decision.resolved = True

    db.commit()
    db.refresh(decision)

    return decision
