import json
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from backend.app.core.config import settings

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    from backend.app.models.decision import DecisionModel
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        count = db.query(DecisionModel).count()

        if count == 0:
            data_file = (
                Path(__file__).resolve().parent.parent
                / "data"
                / "combined_114_records_clean.json"
            )

            with open(data_file, "r", encoding="utf-8") as f:
                records = json.load(f)

            sample_decisions = []

            for item in records:
                sample_decisions.append(
                    DecisionModel(
                        decision_id=item["decision_id"],
                        title=item["title"],
                        department=item["department"],
                        current_stage=item["current_stage"],
                        risk_level=item["risk_level"],
                        recommended_action=item["recommended_action"],
                        estimated_loss=item["estimated_loss"],
                        cost_per_day=item["cost_per_day"],
                        projected_loss_3_days=item["projected_loss_3_days"],
                        projected_loss_7_days=item["projected_loss_7_days"],
                        loss_saved=item["loss_saved"],
                        sla_total_hours=item["sla_total_hours"],
                        elapsed_hours=item["elapsed_hours"],
                        remaining_hours=item["remaining_hours"],
                        human_override=item.get("human_override", False),
                        override_reason=item.get("override_reason"),
                        action_taken=item.get("action_taken"),
                        resolved=item.get("resolved", False),
                        fairness_flag=item.get("fairness_flag", False),
                    )
                )

            db.add_all(sample_decisions)
            db.commit()

    finally:
        db.close()