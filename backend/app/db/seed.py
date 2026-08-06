import json
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Import your database model and Base
from app.models.decision import DecisionRecord
from app.db.database import Base # Adjust if your Base is defined inside models.decision

# Connection string (Remember to change the password if running locally without Docker)
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:YOUR_PASSWORD_HERE@localhost:5432/decide_db")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def seed_database():
    # Set the path to the dataset based on the new folder structure
    FILE_PATH = os.path.join("app", "data", "decisions.json")
    
    # Ensure the table exists in the database
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    try:
        print(f"Loading JSON dataset from {FILE_PATH}...")
        with open(FILE_PATH, "r") as file:
            records = json.load(file)
            
        added_count = 0
        
        for data in records:
            # Check if record already exists to prevent duplicate data
            existing = db.query(DecisionRecord).filter_by(decision_id=data["decision_id"]).first()
            
            if not existing:
                record = DecisionRecord(
                    decision_id=data.get("decision_id"),
                    title=data.get("title"),
                    department=data.get("department"),
                    current_stage=data.get("current_stage"),
                    elapsed_hours=data.get("elapsed_hours"),
                    remaining_hours=data.get("remaining_hours"),
                    breached=data.get("breached"),
                    risk_score=data.get("risk_score"),
                    risk_level=data.get("risk_level"),
                    estimated_loss=data.get("estimated_loss"),
                    recommended_action=data.get("recommended_action"),
                    # JSONB fields
                    delay_reason=data.get("delay_reason"),
                    financial_breakdown=data.get("financial_breakdown"),
                    top_3_recommendations=data.get("top_3_recommendations"),
                    # Default flags
                    human_override=data.get("human_override", False),
                    override_reason=data.get("override_reason"),
                    fairness_flag=data.get("fairness_flag", False),
                    resolved=data.get("resolved", False)
                )
                db.add(record)
                added_count += 1
                
        db.commit()
        print(f"Success! Injected {added_count} new decision records into the database.")
        
    except FileNotFoundError:
        print(f" Error: Could not find '{FILE_PATH}'. Make sure the file exists in that directory.")
    except Exception as e:
        print(f" Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()