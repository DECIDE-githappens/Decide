"""
Unit and Integration Tests for DECIDE LangGraph Orchestrator (graph.py)
=======================================================================
Validates the complete multi-agent workflow lifecycle, routing paths,
Human-in-the-Loop gates, error containment, and API Contract v2.2 conformance.
"""

import os
import sys
import unittest
from unittest.mock import patch
from typing import Any, Dict, List, cast

# Ensure root directory is on Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from langgraph.state import DecideOrchestratorState
from decide.core.models import AgentStatus, AuditVerdict
from graph import (
    app,
    workflow,
    scout_node,
    economist_node,
    advocate_node,
    auditor_node,
    human_in_the_loop_node,
    fallback_error_node,
    route_after_scout,
    route_after_economist,
    route_after_advocate,
    route_after_auditor,
    synthesize_decision_record,
)


class TestDecideOrchestratorGraph(unittest.TestCase):
    """Integration and Unit Test Suite for DECIDE graph.py"""

    def setUp(self) -> None:
        """Set up standard test inputs and mock payloads."""
        self.sample_raw_text = (
            "URGENT: Cloud migration contract renewal with AWS pending CFO sign-off. "
            "Contract ID AWS-9921 for Engineering department. SLA is 48 hours. "
            "Blocked on legal review of indemnity clauses. Daily penalty if delayed is $15,000. "
            "Owner: john.doe@decide.enterprise, Escalation: cfo@decide.enterprise."
        )

        self.mock_scout_payload: Dict[str, Any] = {
            "status": "SUCCESS",
            "decision_id": "DEC-TEST-001",
            "confidence": 98,
            "reasoning": "Scout successfully extracted contract bottleneck details.",
            "output": {
                "decision_id": "DEC-TEST-001",
                "title": "AWS Cloud Migration Contract Renewal",
                "department": "Engineering",
                "decision_type": "Budget Approval",
                "business_unit": "Technology",
                "priority": "High",
                "sla_total_hours": 48,
                "dependencies": ["Legal review", "CFO signature"],
                "current_owner": "john.doe@decide.enterprise",
                "next_escalation": "cfo@decide.enterprise",
            },
        }

        self.mock_economist_payload: Dict[str, Any] = {
            "status": "SUCCESS",
            "confidence": 94,
            "reasoning": "Economist modeled financial delay risk.",
            "output": {
                "breach_probability": 0.85,
                "risk_score": 8.4,
                "risk_level": "High",
                "cost_per_day": 15000.0,
                "estimated_loss": 30000.0,
                "projected_loss_3_days": 45000.0,
                "projected_loss_7_days": 105000.0,
                "ROI_if_resolved": 7.0,
                "primary_root_cause": "Indecision - Legal Terms",
                "secondary_root_cause": "Resource Bottleneck",
                "financial_breakdown": {
                    "revenue_loss": 20000.0,
                    "SLA_penalty": 15000.0,
                    "operational_cost": 5000.0,
                    "customer_churn_cost": 5000.0,
                },
            },
        }

        self.mock_advocate_payload: Dict[str, Any] = {
            "status": "SUCCESS",
            "confidence": 92,
            "reasoning": "Advocate generated prioritized resolution strategy.",
            "data": {
                "recommended_action": "Execute Executive SLA Waiver with Legal Counter-Sign",
                "urgency_level": "CRITICAL",
                "top_3_recommendations": [
                    {
                        "action": "Execute Executive SLA Waiver with Legal Counter-Sign",
                        "confidence_score": 0.95,
                        "reasoning": "Immediately unblocks procurement and mitigates $15,000/day penalty.",
                    },
                    {
                        "action": "Convene Emergency Dual-Signatory Review",
                        "confidence_score": 0.85,
                        "reasoning": "Brings CFO and Legal Counsel into 15-minute alignment.",
                    },
                    {
                        "action": "Request 48-Hour AWS Extension",
                        "confidence_score": 0.70,
                        "reasoning": "Temporarily delays SLA expiration.",
                    },
                ],
                "stakeholders": [
                    {"role": "Engineering Lead", "status": "Approved"},
                    {"role": "Legal Counsel", "status": "Pending"},
                ],
            },
        }

        self.mock_auditor_payload: Dict[str, Any] = {
            "status": "SUCCESS",
            "confidence": 96,
            "reasoning": "Auditor verified compliance and fairness standards.",
            "data": {
                "final_verdict": "APPROVED",
                "compliance_violations": [],
                "bias_check": {"bias_detected": False, "confidence": 0.98},
                "audit_rationale": "Recommended action meets all corporate governance guidelines.",
            },
        }

    def test_01_graph_compilation(self) -> None:
        """Verify graph compiles cleanly and exposes expected nodes."""
        self.assertIsNotNone(app)
        self.assertIsNotNone(workflow)
        node_keys = list(workflow.nodes.keys())
        expected_nodes = [
            "scout_node",
            "economist_node",
            "advocate_node",
            "auditor_node",
            "human_node",
            "error_node",
        ]
        for node in expected_nodes:
            self.assertIn(node, node_keys)

    @patch("graph.run_auditor_agent")
    @patch("graph.run_advocate_agent")
    @patch("graph.run_economist_agent")
    @patch("graph.run_scout_agent")
    def test_02_end_to_end_standard_flow(
        self,
        mock_scout: Any,
        mock_economist: Any,
        mock_advocate: Any,
        mock_auditor: Any,
    ) -> None:
        """Verify full invocation through all 4 agents from raw text input."""
        mock_scout.return_value = self.mock_scout_payload
        mock_economist.return_value = self.mock_economist_payload
        mock_advocate.return_value = self.mock_advocate_payload
        mock_auditor.return_value = self.mock_auditor_payload

        initial_state: DecideOrchestratorState = {
            "raw_input": self.sample_raw_text,
            "decision_id": "DEC-TEST-001",
            "audit_trail": [],
            "errors": [],
            "metadata": {"elapsed_hours": 12.0},
        }

        result = app.invoke(cast(Dict[str, Any], initial_state))

        # Verify state completion
        self.assertIn("decision_id", result)
        self.assertEqual(result["decision_id"], "DEC-TEST-001")
        self.assertEqual(result["current_status"], AgentStatus.APPROVED)
        self.assertEqual(result["current_stage"], "Audited")
        self.assertIsNotNone(result.get("scout_payload"))
        self.assertIsNotNone(result.get("economist_payload"))
        self.assertIsNotNone(result.get("advocate_payload"))
        self.assertIsNotNone(result.get("auditor_payload"))

        # Verify audit trail accumulated entries for all 4 agents
        audit_trail: List[Dict[str, Any]] = result.get("audit_trail", [])
        self.assertEqual(len(audit_trail), 4)
        agent_steps = [entry.get("step") for entry in audit_trail]
        self.assertIn("scout", agent_steps)
        self.assertIn("economist", agent_steps)
        self.assertIn("advocate", agent_steps)
        self.assertIn("auditor", agent_steps)

        # Verify synthesized Decision Record conforms to API Contract v2.2
        rec = result.get("decision_record")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["decision_id"], "DEC-TEST-001")
        self.assertEqual(rec["title"], "AWS Cloud Migration Contract Renewal")
        self.assertEqual(rec["department"], "Engineering")
        self.assertEqual(rec["sla_total_hours"], 48)
        self.assertEqual(rec["breach_probability"], 0.85)
        self.assertEqual(rec["risk_score"], 8.4)
        self.assertEqual(rec["cost_per_day"], 15000.0)
        self.assertEqual(rec["projected_loss_7_days"], 105000.0)
        self.assertEqual(
            rec["recommended_action"],
            "Execute Executive SLA Waiver with Legal Counter-Sign",
        )
        self.assertFalse(rec["fairness_flag"])
        self.assertIn("corporate governance guidelines", rec["audit_notes"])

    @patch("graph.run_auditor_agent")
    @patch("graph.run_advocate_agent")
    @patch("graph.run_economist_agent")
    @patch("graph.run_scout_agent")
    def test_03_auditor_escalation_to_human_node(
        self,
        mock_scout: Any,
        mock_economist: Any,
        mock_advocate: Any,
        mock_auditor: Any,
    ) -> None:
        """Verify when Auditor issues ESCALATED_TO_HUMAN, graph routes to human_node."""
        mock_scout.return_value = self.mock_scout_payload
        mock_economist.return_value = self.mock_economist_payload
        mock_advocate.return_value = self.mock_advocate_payload

        # Auditor escalates to human
        escalation_payload = dict(self.mock_auditor_payload)
        escalation_payload["data"] = {
            "final_verdict": "ESCALATED_TO_HUMAN",
            "compliance_violations": ["Indemnity cap exceeds $100k delegation limit."],
            "bias_check": {"bias_detected": False},
            "audit_rationale": "Requires executive risk committee approval.",
        }
        mock_auditor.return_value = escalation_payload

        initial_state: DecideOrchestratorState = {
            "raw_input": self.sample_raw_text,
            "decision_id": "DEC-TEST-002",
            "audit_trail": [],
            "errors": [],
            "metadata": {"elapsed_hours": 10.0},
        }

        result = app.invoke(cast(Dict[str, Any], initial_state))

        # Workflow paused awaiting human feedback
        self.assertEqual(result["current_status"], AgentStatus.WAITING_FOR_APPROVAL)
        self.assertEqual(result["current_stage"], "Pending Human Review")
        self.assertFalse(result["decision_record"]["resolved"])

        # Step 2: Operator supplies human feedback
        resumed_state = dict(result)
        resumed_state["human_feedback"] = {
            "action_taken": "Execute Executive SLA Waiver with Legal Counter-Sign",
            "approved": True,
            "resolution_time_hours": 10.5,
            "actual_loss": 5000.0,
        }

        resolved_update = human_in_the_loop_node(cast(DecideOrchestratorState, resumed_state))
        self.assertEqual(resolved_update["current_status"], AgentStatus.APPROVED)
        self.assertEqual(resolved_update["current_stage"], "Completed")
        self.assertTrue(resolved_update["decision_record"]["resolved"])
        self.assertEqual(resolved_update["decision_record"]["loss_saved"], 100000.0)

    def test_04_human_in_the_loop_override_flow(self) -> None:
        """Verify HITL correctly flags override when operator selects different action."""
        state_override: DecideOrchestratorState = {
            "decision_id": "DEC-HITL-003",
            "current_status": AgentStatus.WAITING_FOR_APPROVAL,
            "advocate_payload": {
                "status": "SUCCESS",
                "data": {
                    "recommended_action": "Accept Contract As-Is",
                },
            },
            "human_feedback": {
                "action_taken": "Renegotiate SLA Terms with Legal",
                "override_reason": "Executive policy requires strict indemnity cap.",
                "approved": True,
            },
            "decision_record": {
                "decision_id": "DEC-HITL-003",
                "recommended_action": "Accept Contract As-Is",
            },
            "audit_trail": [],
            "errors": [],
        }

        update = human_in_the_loop_node(state_override)

        self.assertEqual(update["current_status"], AgentStatus.APPROVED)
        self.assertTrue(update["decision_record"]["human_override"])
        self.assertEqual(
            update["decision_record"]["override_reason"],
            "Executive policy requires strict indemnity cap.",
        )
        self.assertEqual(
            update["decision_record"]["action_taken"],
            "Renegotiate SLA Terms with Legal",
        )

    def test_05_conditional_routing_logic(self) -> None:
        """Test individual routing functions under different status conditions."""
        # Scout Router
        self.assertEqual(route_after_scout({"current_status": AgentStatus.SUCCESS}), "economist_node")
        self.assertEqual(route_after_scout({"current_status": AgentStatus.FAILED}), "error_node")
        self.assertEqual(route_after_scout({"current_status": AgentStatus.LOW_CONFIDENCE}), "error_node")
        self.assertEqual(route_after_scout({"current_status": AgentStatus.NEED_MORE_INFORMATION}), "human_node")

        # Economist Router
        self.assertEqual(route_after_economist({"current_status": AgentStatus.SUCCESS}), "advocate_node")
        self.assertEqual(route_after_economist({"current_status": AgentStatus.FAILED}), "error_node")

        # Advocate Router
        self.assertEqual(route_after_advocate({"current_status": AgentStatus.SUCCESS}), "auditor_node")
        self.assertEqual(route_after_advocate({"current_status": AgentStatus.FAILED}), "error_node")

        # Auditor Router
        self.assertEqual(route_after_auditor({"current_status": AgentStatus.APPROVED}), "__end__")
        self.assertEqual(route_after_auditor({"current_status": AgentStatus.SUCCESS}), "__end__")
        self.assertEqual(route_after_auditor({"current_status": AgentStatus.WAITING_FOR_APPROVAL}), "human_node")
        self.assertEqual(route_after_auditor({"current_status": AgentStatus.FAILED}), "error_node")

    def test_06_fallback_error_node(self) -> None:
        """Verify error node consolidates errors and updates status and stage."""
        state_failed: DecideOrchestratorState = {
            "current_status": AgentStatus.FAILED,
            "errors": ["Connection timeout reaching pricing engine.", "Failed to calculate CoD."],
            "audit_trail": [],
        }

        update = fallback_error_node(state_failed)
        self.assertEqual(update["current_stage"], "Failed")
        self.assertEqual(len(update["audit_trail"]), 1)
        self.assertIn("Failed to calculate CoD", update["audit_trail"][0]["summary"])

    @patch("graph.run_scout_agent")
    def test_07_upstream_scout_failure_routes_to_error_node(self, mock_scout: Any) -> None:
        """Verify graph automatically routes to error_node when upstream agent fails."""
        mock_scout.side_effect = RuntimeError("Database connector connection failure.")

        initial_state: DecideOrchestratorState = {
            "raw_input": self.sample_raw_text,
            "decision_id": "DEC-FAIL-001",
            "audit_trail": [],
            "errors": [],
        }

        result = app.invoke(cast(Dict[str, Any], initial_state))

        self.assertEqual(result["current_status"], AgentStatus.FAILED)
        self.assertEqual(result["current_stage"], "Failed")
        self.assertGreaterEqual(len(result["errors"]), 1)
        self.assertIn("Database connector connection failure", result["errors"][0])
        self.assertEqual(result["audit_trail"][-1]["step"], "fallback_error")

    def test_08_immutability_and_additive_reducers(self) -> None:
        """Verify that state is updated immutably and lists append cleanly."""
        state_1: DecideOrchestratorState = {
            "raw_input": "Simple HR approval request.",
            "audit_trail": [{"step": "init", "summary": "Initial seed"}],
            "errors": ["Existing warning"],
        }

        # Perform a human-in-the-loop update
        res = human_in_the_loop_node(state_1)

        # Original state is unchanged
        self.assertEqual(len(state_1["audit_trail"]), 1)
        self.assertEqual(len(state_1["errors"]), 1)

        # Result contains incremental update
        self.assertEqual(len(res["audit_trail"]), 1)
        self.assertEqual(res["audit_trail"][0]["step"], "human_in_the_loop")


if __name__ == "__main__":
    unittest.main()
