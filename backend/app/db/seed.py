import json
from pathlib import Path

from app.db.database import Base, SessionLocal, engine
from app.models.decision import DecisionRecord

DATASET_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "combined_114_records_clean.json"
)


def _record_from_dict(data: dict) -> DecisionRecord:
    return DecisionRecord(
        decision_id=data["decision_id"],
        title=data.get("title"),
        department=data.get("department"),
        decision_type=data.get("decision_type"),
        business_unit=data.get("business_unit"),
        priority=data.get("priority"),
        created_date=data.get("created_date"),
        last_updated=data.get("last_updated"),
        current_stage=data.get("current_stage"),
        current_owner=data.get("current_owner"),
        next_escalation=data.get("next_escalation"),
        sla_total_hours=data.get("sla_total_hours", 0),
        elapsed_hours=data.get("elapsed_hours", 0),
        remaining_hours=data.get("remaining_hours", 0),
        breached=data.get("breached", False),
        days_pending=data.get("days_pending", 0),
        delay_reason=data.get("delay_reason"),
        dependencies=data.get("dependencies"),
        breach_probability=data.get("breach_probability"),
        risk_score=data.get("risk_score", 0),
        risk_level=data.get("risk_level"),
        business_risk=data.get("business_risk"),
        compliance_risk=data.get("compliance_risk"),
        reputation_risk=data.get("reputation_risk"),
        prediction_confidence=data.get("prediction_confidence"),
        cost_per_day=data.get("cost_per_day", 0),
        estimated_loss=data.get("estimated_loss", 0),
        projected_loss_3_days=data.get("projected_loss_3_days", 0),
        projected_loss_7_days=data.get("projected_loss_7_days", 0),
        financial_breakdown=data.get("financial_breakdown"),
        ROI_if_resolved=data.get("ROI_if_resolved"),
        primary_root_cause=data.get("primary_root_cause"),
        secondary_root_cause=data.get("secondary_root_cause"),
        stakeholders=data.get("stakeholders"),
        top_3_recommendations=data.get("top_3_recommendations"),
        recommended_action=data.get("recommended_action"),
        action_reason=data.get("action_reason"),
        action_taken=data.get("action_taken"),
        resolved=data.get("resolved", False),
        resolution_time_hours=data.get("resolution_time_hours"),
        actual_loss=data.get("actual_loss"),
        loss_saved=data.get("loss_saved"),
        human_override=data.get("human_override", False),
        override_reason=data.get("override_reason"),
        fairness_flag=data.get("fairness_flag", False),
        audit_notes=data.get("audit_notes"),
    )


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        if not DATASET_FILE.exists():
            print(f"Warning: dataset not found at {DATASET_FILE}")
            return

        with open(DATASET_FILE, "r", encoding="utf-8") as file:
            records = json.load(file)

        added_count = 0
        for data in records:
            existing = (
                db.query(DecisionRecord)
                .filter_by(decision_id=data["decision_id"])
                .first()
            )
            if not existing:
                db.add(_record_from_dict(data))
                added_count += 1

        db.commit()
        print(f"Seeded {added_count} decision records.")
    except Exception as exc:
        db.rollback()
        print(f"Error seeding database: {exc}")
        raise
    finally:
        db.close()


def init_db() -> None:
    seed_database()


if __name__ == "__main__":
    seed_database()
