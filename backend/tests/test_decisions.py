from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.db.database import init_db

init_db()
client = TestClient(app)

def test_get_decision_success():
    response = client.get("/v1/decisions/DEC-101")
    assert response.status_code == 200
    data = response.json()
    assert data["decision_id"] == "DEC-101"
    assert data["title"] == "Vendor Contract Renewal SLA Breach"
    assert data["department"] == "Procurement"
    assert data["recommended_action"] == "Escalate to Legal"
    assert isinstance(data["estimated_loss"], (float, int))

def test_get_decision_not_found():
    response = client.get("/v1/decisions/NONEXISTENT-ID")
    assert response.status_code == 404
    assert "detail" in response.json()

def test_draft_action_success():
    response = client.post("/v1/decisions/DEC-101/draft-action")
    assert response.status_code == 200
    data = response.json()
    assert data == {"content": "Subject: Urgent Escalation required for..."}

def test_resolve_matching_action_success():
    payload = {
        "action_taken": "Escalate to Legal",
        "override_reason": None
    }
    response = client.post("/v1/decisions/DEC-101/resolve", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["resolved"] is True
    assert data["human_override"] is False
    assert data["action_taken"] == "Escalate to Legal"

def test_resolve_override_without_reason_returns_422():
    # DEC-102 recommended action is 'Approve Exception'. We supply 'Reject Request' to trigger override.
    payload = {
        "action_taken": "Reject Request",
        "override_reason": ""
    }
    response = client.post("/v1/decisions/DEC-102/resolve", json=payload)
    assert response.status_code == 422

def test_resolve_override_with_reason_success():
    # DEC-103 recommended action is 'Request Additional Data'. We supply 'Escalate to Legal' with reason.
    payload = {
        "action_taken": "Escalate to Legal",
        "override_reason": "Executive authorization granted due to urgency."
    }
    response = client.post("/v1/decisions/DEC-103/resolve", json=payload)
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
    # DEC-101 and DEC-103 were resolved in previous tests above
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

