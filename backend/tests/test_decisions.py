from fastapi.testclient import TestClient

from app.main import app
from app.db.seed import init_db

init_db()
client = TestClient(app)


def test_get_decision_success():
    response = client.get("/v1/decisions/DEC-1002")
    assert response.status_code == 200
    data = response.json()
    assert data["decision_id"] == "DEC-1002"
    assert data["title"] == "EMEA Logistics Vendor Selection"
    assert data["department"] == "Procurement"
    assert data["recommended_action"] == "Expedite InfoSec review via exception"
    assert isinstance(data["estimated_loss"], (float, int))


def test_get_decision_not_found():
    response = client.get("/v1/decisions/NONEXISTENT-ID")
    assert response.status_code == 404
    assert "detail" in response.json()


from unittest.mock import patch, MagicMock

@patch('app.core.llm.LLMManager.generate', return_value=MagicMock(content="Subject: Urgent Escalation required for..."))
def test_draft_action_success(mock_generate):
    response = client.post("/v1/decisions/DEC-1002/draft-action")
    assert response.status_code == 200
    data = response.json()
    assert data == {"content": "Subject: Urgent Escalation required for..."}


def test_resolve_matching_action_success():
    payload = {
        "action_taken": "Expedite InfoSec review via exception",
        "override_reason": None,
    }
    response = client.post("/v1/decisions/DEC-1002/resolve", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["resolved"] is True
    assert data["human_override"] is False
    assert data["action_taken"] == "Expedite InfoSec review via exception"


def test_resolve_override_without_reason_returns_422():
    payload = {
        "action_taken": "Reject Request",
        "override_reason": "",
    }
    response = client.post("/v1/decisions/DEC-1003/resolve", json=payload)
    assert response.status_code == 422


def test_resolve_override_with_reason_success():
    payload = {
        "action_taken": "Approve with immediate equity adjustment clause",
        "override_reason": "Executive authorization granted due to urgency.",
    }
    response = client.post("/v1/decisions/DEC-1003/resolve", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["resolved"] is True
    assert data["human_override"] is True
    assert data["override_reason"] == "Executive authorization granted due to urgency."


def test_get_decisions_list_default_unresolved():
    response = client.get("/v1/decisions")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for dec in data:
        assert dec["resolved"] is False


def test_get_decisions_list_resolved_true():
    response = client.get("/v1/decisions?resolved=true")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for dec in data:
        assert dec["resolved"] is True


def test_get_decisions_list_composable_filters():
    response = client.get("/v1/decisions?resolved=true&human_override=true")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for dec in data:
        assert dec["resolved"] is True
        assert dec["human_override"] is True


def test_dashboard_summary():
    response = client.get("/v1/dashboard/summary")
    assert response.status_code == 200
    data = response.json()
    assert "total_open_decisions" in data
    assert "total_estimated_loss_per_day" in data
    assert "breached_count" in data
    assert "critical_count" in data
    assert "avg_decision_age_days" in data
