import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.db.seed import init_db
from app.db.database import SessionLocal
from app.models.decision import DecisionRecord

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    init_db()
    yield

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def mock_llm_generate(*args, **kwargs):
    agent_name = kwargs.get('agent_name')
    if not agent_name and len(args) > 0:
        # If it's a bound method patch, args[0] might be 'self', so check if it's string
        if isinstance(args[0], str):
            agent_name = args[0]
        elif len(args) > 1 and isinstance(args[1], str):
            agent_name = args[1]

    if agent_name == "Scout":
        return MagicMock(title="Test", department="Test", priority="High", decision_type="Other", business_unit="Corp", sla_total_hours=72, dependencies=[])
    elif agent_name == "Economist":
        return MagicMock()
    elif agent_name == "Advocate":
        return MagicMock(
            recommendations=[
                MagicMock(
                    action="Act",
                    action_type="Standard Followup",
                    confidence_score=0.9,
                    reasoning="R",
                    estimated_cost=1,
                    estimated_savings=2,
                    effort_level="Low"
                )
            ],
            recommended_action="Do this",
            stakeholders=["IT"]
        )
    elif agent_name == "Auditor":
        return MagicMock(bias_detected=False, fairness_score=100, audit_rationale="Ok", final_verdict="APPROVED")
    
    return MagicMock()


def create_partial_record(db, decision_id, stage):
    # Base record (raw)
    record = DecisionRecord(
        decision_id=decision_id,
        title="Pending Decision Extraction",
        department="Operations",
        current_stage="Pending",
        sla_total_hours=72,
        elapsed_hours=0,
        risk_score=None,
        risk_level=None,
        estimated_loss=None,
        cost_per_day=None,
        projected_loss_3_days=None,
        projected_loss_7_days=None,
        fairness_flag=None,
        audit_notes=None,
        recommended_action=None,
        top_3_recommendations=None,
    )

    if stage >= 1: # Scout complete
        record.title = "Test Decision"
        record.department = "Test Dept"
        record.priority = "High"
        record.decision_type = "Other"
        record.business_unit = "Corp"
        record.dependencies = []
        record.current_stage = "Scouted"

    if stage >= 2: # Economist complete
        record.risk_score = 80
        record.risk_level = "High"
        record.estimated_loss = 10000.0
        record.primary_root_cause = "Process"
        record.current_stage = "Priced"

    if stage >= 3: # Advocate complete
        record.recommended_action = "Do something"
        record.current_stage = "Recommended"

    if stage >= 4: # Auditor complete
        record.fairness_flag = False
        record.audit_notes = "Looks good"
        record.current_stage = "Audited"

    db.merge(record)
    db.commit()

@patch('app.core.llm.LLMManager.generate', side_effect=mock_llm_generate)
def test_pipeline_fully_completed_record(mock_generate, client, db_session):
    create_partial_record(db_session, "DEC-TEST-1", 4)
    response = client.post("/v1/decisions/DEC-TEST-1/analyze")
    assert response.status_code == 200
    mock_generate.assert_not_called()

@patch('app.core.llm.LLMManager.generate', side_effect=mock_llm_generate)
def test_pipeline_scout_economist_complete(mock_generate, client, db_session):
    create_partial_record(db_session, "DEC-TEST-2", 2)
    response = client.post("/v1/decisions/DEC-TEST-2/analyze")
    assert response.status_code == 200
    assert mock_generate.call_count > 0

@patch('app.core.llm.LLMManager.generate', side_effect=mock_llm_generate)
def test_pipeline_scout_complete(mock_generate, client, db_session):
    create_partial_record(db_session, "DEC-TEST-3", 1)
    response = client.post("/v1/decisions/DEC-TEST-3/analyze")
    assert response.status_code == 200
    assert mock_generate.call_count > 0

@patch('app.core.llm.LLMManager.generate', side_effect=mock_llm_generate)
def test_pipeline_new_unstructured(mock_generate, client, db_session):
    create_partial_record(db_session, "DEC-TEST-4", 0)
    response = client.post("/v1/decisions/DEC-TEST-4/analyze")
    assert response.status_code == 200
    assert mock_generate.call_count > 0

@patch('app.core.llm.LLMManager.generate', side_effect=mock_llm_generate)
def test_pipeline_structured_record_scout(mock_generate, client, db_session):
    create_partial_record(db_session, "DEC-TEST-5", 0)
    response = client.post("/v1/decisions/DEC-TEST-5/analyze")
    assert response.status_code == 200

@patch('app.core.llm.LLMManager.generate', side_effect=mock_llm_generate)
def test_pipeline_repeat_analysis(mock_generate, client, db_session):
    create_partial_record(db_session, "DEC-TEST-6", 4)
    response = client.post("/v1/decisions/DEC-TEST-6/analyze")
    assert response.status_code == 200
    mock_generate.assert_not_called()

@patch('app.core.llm.LLMManager.generate', return_value=MagicMock(content="Subject: Approval Required\n\nBody: Complete Draft"))
def test_draft_action_resolution_workspace(mock_generate, client, db_session):
    # Advocate output missing initially
    create_partial_record(db_session, "DEC-TEST-7", 2)
    response = client.post("/v1/decisions/DEC-TEST-7/draft-action")
    assert response.status_code == 200
    assert mock_generate.call_count == 1
    
    data = response.json()
    assert "Subject: Approval Required" in data["content"]
