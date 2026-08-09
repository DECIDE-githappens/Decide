import os
import sys
import argparse
import logging
from typing import Dict, Any

from app.db.database import SessionLocal
from app.models.decision import DecisionRecord
from app.agents.decide.core.models import AgentStatus
from app.agents.decide.orchestrator.graph import (
    app as orchestrator_app,
    has_valid_scout_state,
    has_valid_economist_state,
    has_valid_advocate_state,
    has_valid_auditor_state,
)

logger = logging.getLogger("DECIDE.CompleteAI")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

def audit_records(db) -> Dict[str, Any]:
    records = db.query(DecisionRecord).filter(DecisionRecord.resolved == False).all()
    stats = {
        "total": len(records),
        "complete": 0,
        "scout_missing": 0,
        "economist_missing": 0,
        "advocate_missing": 0,
        "auditor_missing": 0,
        "missing_records": []
    }
    
    for r in records:
        rec_dict = {c.name: getattr(r, c.name) for c in r.__table__.columns}
        
        needs_scout = not has_valid_scout_state(rec_dict)
        needs_econ = not has_valid_economist_state(rec_dict)
        needs_advocate = not has_valid_advocate_state(rec_dict)
        needs_auditor = not has_valid_auditor_state(rec_dict)
        
        if not (needs_scout or needs_econ or needs_advocate or needs_auditor):
            stats["complete"] += 1
        else:
            stats["missing_records"].append(r)
            if needs_scout: stats["scout_missing"] += 1
            if needs_econ: stats["economist_missing"] += 1
            if needs_advocate: stats["advocate_missing"] += 1
            if needs_auditor: stats["auditor_missing"] += 1
            
    return stats

def run_completion():
    parser = argparse.ArgumentParser(description="Complete missing AI records.")
    parser.add_argument("--audit", action="store_true", help="Only audit records, do not process.")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        stats = audit_records(db)
        
        print("\n=== AI COMPLETION AUDIT ===")
        print(f"Total records: {stats['total']}")
        print(f"Already complete: {stats['complete']}")
        print(f"Requiring Scout: {stats['scout_missing']}")
        print(f"Requiring Economist: {stats['economist_missing']}")
        print(f"Requiring Advocate: {stats['advocate_missing']}")
        print(f"Requiring Auditor: {stats['auditor_missing']}")
        print("===========================\n")
        
        if args.audit:
            return
            
        print("Starting processing of incomplete records...\n")
        
        for decision in stats["missing_records"]:
            logger.info(f"Processing Decision: {decision.decision_id}")
            
            rec_dict = {c.name: getattr(decision, c.name) for c in decision.__table__.columns}
            
            state = {
                "decision_id": decision.decision_id,
                "raw_input": rec_dict,
                "current_status": AgentStatus.SUCCESS,
                "current_stage": decision.current_stage,
                "metadata": {"elapsed_hours": decision.elapsed_hours},
                "decision_record": rec_dict,
                "audit_trail": [],
                "errors": []
            }
            
            try:
                final_state = orchestrator_app.invoke(state)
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

                db.commit()
                logger.info(f"Successfully processed and committed {decision.decision_id}")
                
            except Exception as e:
                logger.error(f"Failed to process {decision.decision_id}: {str(e)}")
                db.rollback()
                
                # Check for quota exhaustion and stop safely
                if "QuotaExhaustedError" in str(type(e).__name__) or "quota" in str(e).lower():
                    logger.critical("Quota exhausted! Stopping processing safely.")
                    break
                    
        print("\nProcessing complete. Running final audit...")
        final_stats = audit_records(db)
        print("\n=== FINAL AUDIT ===")
        print(f"Total records: {final_stats['total']}")
        print(f"Already complete: {final_stats['complete']}")
        print(f"Requiring Scout: {final_stats['scout_missing']}")
        print(f"Requiring Economist: {final_stats['economist_missing']}")
        print(f"Requiring Advocate: {final_stats['advocate_missing']}")
        print(f"Requiring Auditor: {final_stats['auditor_missing']}")
        print("===================\n")
                
    finally:
        db.close()

if __name__ == "__main__":
    run_completion()
