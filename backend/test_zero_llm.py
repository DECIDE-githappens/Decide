import json
import logging
import os
from unittest.mock import patch

# Set environment
os.environ["DECIDE_ENV"] = "testing"

from app.agents.decide_scout_agent.agent import run_scout_agent
from app.agents.decide_economist_agent.agent import run_economist_agent
from app.agents.decide.orchestrator.graph import scout_node, economist_node
from app.core.llm import llm_manager, tracker

structured_input = {
    "decision_id": "DEC-9999",
    "title": "Test Deterministic Approval",
    "department": "Finance",
    "decision_type": "Budget Approval",
    "business_unit": "Corporate",
    "priority": "High",
    "sla_total_hours": 72,
    "elapsed_hours": 24,
    "current_owner": "Manager",
    "next_escalation": "Director",
    "dependencies": ["InfoSec"],
    "explicit_base_cost": 25000.0,
    "primary_root_cause": "Process - Resource Bottleneck",
    "business_risk": "High"
}

unstructured_input = {
    "decision_id": "DEC-8888",
    "raw_content": "Hey, we really need to approve the budget for the new servers immediately because operations is stalled."
}

def test_structured():
    print("\n--- Testing Structured Input ---")
    tracker.logical_calls = {"Scout": 0, "Economist": 0, "Advocate": 0, "Auditor": 0}
    
    state = {
        "raw_input": structured_input,
        "metadata": {"elapsed_hours": 24.0},
        "decision_id": "DEC-9999"
    }
    
    scout_result = scout_node(state)
    state.update(scout_result)
    
    economist_result = economist_node(state)
    state.update(economist_result)
    
    calls = sum(tracker.logical_calls.values())
    print(f"Total LLM calls for structured: {calls}")
    if calls > 0:
        print("FAIL: Expected 0 LLM calls.")
    else:
        print("PASS: 0 LLM calls.")
        
    print(f"Risk Score: {state['decision_record']['risk_score']}")
    print(f"Primary Root Cause: {state['decision_record']['primary_root_cause']}")

def test_unstructured():
    print("\n--- Testing Unstructured Input ---")
    tracker.logical_calls = {"Scout": 0, "Economist": 0, "Advocate": 0, "Auditor": 0}
    
    state = {
        "raw_input": unstructured_input["raw_content"],
        "metadata": {"elapsed_hours": 24.0},
        "decision_id": "DEC-8888"
    }
    
    scout_result = scout_node(state)
    state.update(scout_result)
    
    economist_result = economist_node(state)
    state.update(economist_result)
    
    calls = sum(tracker.logical_calls.values())
    print(f"Total LLM calls for unstructured: {calls}")
    if calls < 2:
        print("FAIL: Expected LLM calls for unstructured extraction.")
    else:
        print("PASS: Used LLM for unstructured data.")
        
    print(f"Risk Score: {state['decision_record']['risk_score']}")
    print(f"Primary Root Cause: {state['decision_record']['primary_root_cause']}")

if __name__ == "__main__":
    logging.basicConfig(level=logging.ERROR)
    test_structured()
    test_unstructured()
