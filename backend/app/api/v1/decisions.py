from typing import List, Optional

import logging
import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.db.database import get_db
from app.models.decision import DecisionRecord
from app.schemas.decision import (
    DecisionRecordResponse,
    DraftActionResponse,
    ResolveDecisionRequest,
)
from app.agents.decide.core.models import AgentStatus
from app.agents.decide.orchestrator.graph import app as orchestrator_app

router = APIRouter()
logger = logging.getLogger("DECIDE.API")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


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

    return query.order_by(DecisionRecord.risk_score.desc().nulls_last()).all()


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
        
    from app.core.llm import llm_manager
    
    # Check if we have the needed context from the database
    safe_title = decision.title or "Unknown Decision"
    safe_cause = decision.primary_root_cause or "Unknown Cause"
    safe_action = decision.recommended_action or "Not yet analyzed."
    owner = decision.current_owner or "Unassigned"
    
    prompt = f"""
    You are the DECIDE AI Advocate Agent. Write a COMPLETE actionable email draft for the following delayed decision.

    Context:
    Decision: {safe_title}
    Owner: {owner}
    Elapsed Hours: {decision.elapsed_hours}
    Primary Root Cause: {safe_cause}
    Risk Score: {decision.risk_score}/10
    Recommended Action: {safe_action}
    Projected 7-Day Loss: ${decision.projected_loss_7_days if decision.projected_loss_7_days is not None else 0}

    Include:
    1. Subject line (e.g., 'Approval Required: ...')
    2. Body greeting the owner
    3. Current business impact and urgency
    4. Recommended action
    5. Reason
    6. Next steps

    Format your response purely as the email text without markdown code blocks.
    """
    
    # We use LLMManager directly
    try:
        class DraftResponse(BaseModel):
            content: str
            
        result = llm_manager.generate(
            agent_name="Advocate",
            system_prompt="You are a professional business AI assistant.",
            user_prompt=prompt,
            response_model=DraftResponse
        )
        response_text = result.content
    except Exception as e:
        logger.error(f"[AI FLOW] Advocate draft generation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Draft generation failed: {str(e)}"
        )
        
    return DraftActionResponse(content=response_text)


@router.post("/{decision_id}/analyze", response_model=DecisionRecordResponse)
def analyze_decision(decision_id: str, db: Session = Depends(get_db)):
    logger.info(f"[AI FLOW] Request received to analyze decision {decision_id}")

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
    logger.info(f"[AI FLOW] Loaded DecisionRecord {decision_id}")

    decision_dict = {
        column.name: getattr(decision, column.name)
        for column in decision.__table__.columns
    }

    state = {
        "decision_id": decision_id,
        "raw_input": decision_dict,
        "current_status": AgentStatus.SUCCESS,
        "current_stage": decision.current_stage,
        "metadata": {"elapsed_hours": decision.elapsed_hours},
        "decision_record": decision_dict,
        "audit_trail": [],
        "errors": []
    }

    logger.info(f"[AI FLOW] Calling Orchestrator for {decision_id}")

    try:
        final_state = orchestrator_app.invoke(state)
    except Exception as e:
        logger.error(f"[AI FLOW] Orchestrator failed for {decision_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI analysis failed: {str(e)}"
        )

    # Check execution
    trail = final_state.get("audit_trail", [])
    has_failure = False
    for entry in trail:
        agent_name = entry.get("agent", "Unknown")
        status_val = entry.get("status", "UNKNOWN")
        if agent_name in ["Scout", "Economist", "Advocate", "Auditor"]:
            if status_val == AgentStatus.FAILED.value:
                logger.error(f"[AI FLOW] {agent_name} failed")
                has_failure = True
            else:
                logger.info(f"[AI FLOW] {agent_name} completed successfully")
    
    current_status = final_state.get("current_status")
    if current_status == AgentStatus.FAILED or has_failure:
        pipeline_failed = True
    else:
        pipeline_failed = False

    logger.info(f"[AI FLOW] Persisting result for {decision_id}")

    final_record = final_state.get("decision_record", {})

    update_fields = [
        "title", "department", "decision_type", "business_unit", "priority",
        "current_stage", "current_owner", "next_escalation", "sla_total_hours",
        "remaining_hours", "breached", "days_pending", "delay_reason", "dependencies",
        "breach_probability", "risk_score", "risk_level", "business_risk", 
        "compliance_risk", "reputation_risk", "prediction_confidence", "cost_per_day",
        "estimated_loss", "projected_loss_3_days", "projected_loss_7_days", 
        "financial_breakdown", "ROI_if_resolved", "primary_root_cause", 
        "secondary_root_cause", "stakeholders", "top_3_recommendations", 
        "recommended_action", "action_reason", "fairness_flag", "audit_notes"
    ]

    for field in update_fields:
        if field in final_record and final_record[field] is not None:
            setattr(decision, field, final_record[field])

    try:
        db.commit()
        db.refresh(decision)
    except Exception as e:
        db.rollback()
        logger.error(f"[AI FLOW] Database update failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save AI results to database."
        )

    if pipeline_failed:
        logger.error(f"[AI FLOW] Pipeline execution failed for {decision_id}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI pipeline execution failed. See logs for details."
        )

    logger.info(f"[AI FLOW] Completed {decision_id}")
    return decision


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
