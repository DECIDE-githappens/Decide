"""
DECIDE Multi-Agent Governance System - Advocate Agent Unit Test Suite
=====================================================================
Comprehensive unit tests verifying Pydantic models, deterministic heuristics,
urgency mapping, cost clamping, net savings calculation, and API Contract v2 envelopes.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

# Setup sys.path
current_dir = Path(__file__).resolve().parent
parent_dir = current_dir.parent
if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from decide_advocate_agent.models import (
    AgentStatus,
    UrgencyLevel,
    ActionType,
    AdvocateRecommendation,
    AdvocateDecisionOutput,
    CandidateRecommendation,
    AdvocateLLMExtractionResult,
    AdvocateDecisionInput,
    AdvocateAgentResponse,
)
from decide_advocate_agent.agent import (
    AdvocateAgent,
    map_risk_to_urgency,
    calculate_net_savings,
    format_top_3_recommendations,
    run_advocate_agent,
)
from decide_advocate_agent.security import mask_pii


class TestAdvocateModels(unittest.TestCase):
    """Test suite for Pydantic data models and validation constraints."""

    def test_urgency_level_enum_values(self):
        self.assertEqual(UrgencyLevel.IMMEDIATE.value, "Immediate")
        self.assertEqual(UrgencyLevel.HIGH.value, "High")
        self.assertEqual(UrgencyLevel.MEDIUM.value, "Medium")
        self.assertEqual(UrgencyLevel.LOW.value, "Low")

    def test_action_type_enum_values(self):
        expected_types = {
            "Executive Override",
            "Resource Reallocation",
            "Vendor Escalation",
            "Process Bypass",
            "Stakeholder Alignment",
            "Standard Followup",
        }
        actual_types = {action.value for action in ActionType}
        self.assertEqual(actual_types, expected_types)

    def test_recommendation_valid(self):
        rec = AdvocateRecommendation(
            recommendation_id="REC-01",
            action="Authorize Executive Proxy Approval",
            action_type=ActionType.EXECUTIVE_OVERRIDE,
            confidence_score=0.95,
            reasoning="Directly mitigates approval vacation bottleneck.",
            target_owner_role="VP of Engineering",
            estimated_cost_to_execute=0.0,
            net_savings=50000.0,
        )
        self.assertEqual(rec.recommendation_id, "REC-01")
        self.assertEqual(rec.net_savings, 50000.0)

    def test_recommendation_negative_cost_rejected_by_model(self):
        with self.assertRaises(Exception):
            AdvocateRecommendation(
                recommendation_id="REC-01",
                action="Test Action",
                action_type=ActionType.PROCESS_BYPASS,
                confidence_score=0.90,
                reasoning="Test",
                target_owner_role="Manager",
                estimated_cost_to_execute=-500.0,  # Negative cost invalid
                net_savings=1000.0,
            )

    def test_decision_output_enforces_exactly_3_recommendations(self):
        recs = [
            AdvocateRecommendation(
                recommendation_id=f"REC-{i:02d}",
                action=f"Action {i}",
                action_type=ActionType.STANDARD_FOLLOWUP,
                confidence_score=0.9,
                reasoning="Rationale",
                target_owner_role="Role",
                estimated_cost_to_execute=0.0,
                net_savings=1000.0,
            )
            for i in range(1, 4)
        ]
        # Exactly 3 succeeds
        output = AdvocateDecisionOutput(
            stakeholders=["Finance", "IT"],
            top_3_recommendations=recs,
            recommended_action="Execute primary intervention immediately.",
            overall_urgency=UrgencyLevel.HIGH,
        )
        self.assertEqual(len(output.top_3_recommendations), 3)

        # 2 recommendations fails validator
        with self.assertRaises(ValueError):
            AdvocateDecisionOutput(
                stakeholders=["Finance"],
                top_3_recommendations=recs[:2],
                recommended_action="Execute immediately.",
                overall_urgency=UrgencyLevel.HIGH,
            )


class TestDeterministicHeuristics(unittest.TestCase):
    """Test suite for Python deterministic calculations (Urgency, Cost Clamping, Net Savings)."""

    def test_map_risk_to_urgency(self):
        # risk_score >= 8.0 -> Immediate
        self.assertEqual(map_risk_to_urgency(10.0), UrgencyLevel.IMMEDIATE)
        self.assertEqual(map_risk_to_urgency(8.5), UrgencyLevel.IMMEDIATE)
        self.assertEqual(map_risk_to_urgency(8.0), UrgencyLevel.IMMEDIATE)

        # risk_score >= 5.0 -> High
        self.assertEqual(map_risk_to_urgency(7.9), UrgencyLevel.HIGH)
        self.assertEqual(map_risk_to_urgency(6.0), UrgencyLevel.HIGH)
        self.assertEqual(map_risk_to_urgency(5.0), UrgencyLevel.HIGH)

        # risk_score >= 2.0 -> Medium
        self.assertEqual(map_risk_to_urgency(4.9), UrgencyLevel.MEDIUM)
        self.assertEqual(map_risk_to_urgency(3.5), UrgencyLevel.MEDIUM)
        self.assertEqual(map_risk_to_urgency(2.0), UrgencyLevel.MEDIUM)

        # risk_score < 2.0 -> Low
        self.assertEqual(map_risk_to_urgency(1.9), UrgencyLevel.LOW)
        self.assertEqual(map_risk_to_urgency(0.0), UrgencyLevel.LOW)

    def test_calculate_net_savings_clamping(self):
        # Normal positive cost
        cost, savings = calculate_net_savings(projected_loss_7_days=50000.0, estimated_cost=5000.0)
        self.assertEqual(cost, 5000.0)
        self.assertEqual(savings, 45000.0)

        # Zero cost
        cost, savings = calculate_net_savings(projected_loss_7_days=30000.0, estimated_cost=0.0)
        self.assertEqual(cost, 0.0)
        self.assertEqual(savings, 30000.0)

        # Negative cost hallucination -> clamped to 0.0
        cost, savings = calculate_net_savings(projected_loss_7_days=25000.0, estimated_cost=-1500.0)
        self.assertEqual(cost, 0.0)
        self.assertEqual(savings, 25000.0)

        # Cost exceeding projected loss -> negative net savings allowed
        cost, savings = calculate_net_savings(projected_loss_7_days=10000.0, estimated_cost=18000.0)
        self.assertEqual(cost, 18000.0)
        self.assertEqual(savings, -8000.0)

    def test_format_top_3_recommendations_padding_and_ids(self):
        candidates = [
            CandidateRecommendation(
                action="Candidate 1",
                action_type=ActionType.EXECUTIVE_OVERRIDE,
                confidence_score=0.95,
                reasoning="Reason 1",
                target_owner_role="VP",
                estimated_cost_to_execute=1000.0,
            )
        ]
        formatted = format_top_3_recommendations(
            candidates=candidates,
            projected_loss_7_days=50000.0,
            primary_root_cause="Vendor - Unresponsive",
            risk_score=8.5,
        )
        self.assertEqual(len(formatted), 3)
        self.assertEqual(formatted[0].recommendation_id, "REC-01")
        self.assertEqual(formatted[1].recommendation_id, "REC-02")
        self.assertEqual(formatted[2].recommendation_id, "REC-03")
        self.assertEqual(formatted[0].estimated_cost_to_execute, 1000.0)
        self.assertEqual(formatted[0].net_savings, 49000.0)

    def test_format_top_3_recommendations_short_field_sanitization(self):
        # Test candidate with 1-character action and 1-character owner role (e.g. 'A')
        candidates = [
            CandidateRecommendation(
                action="A",  # len < 3
                action_type=ActionType.PROCESS_BYPASS,
                confidence_score=0.90,
                reasoning="Short test",
                target_owner_role="X",  # len < 2
                estimated_cost_to_execute=0.0,
            )
        ]
        formatted = format_top_3_recommendations(
            candidates=candidates,
            projected_loss_7_days=10000.0,
            primary_root_cause="Process - Indecision",
            risk_score=6.0,
        )
        self.assertEqual(len(formatted), 3)
        self.assertEqual(formatted[0].action, "Resolve Process - Indecision Bottleneck")
        self.assertEqual(formatted[0].target_owner_role, "Executive Lead")
        self.assertEqual(formatted[0].recommendation_id, "REC-01")


class TestAdvocateAgentExecution(unittest.TestCase):
    """Test suite for full Advocate Agent pipeline execution with mocked LLM."""

    def test_process_record_success(self):
        agent = AdvocateAgent()
        agent._call_llm = MagicMock(return_value=AdvocateLLMExtractionResult(
            stakeholders=["Finance", "Operations", "VP of Engineering"],
            recommendations=[
                CandidateRecommendation(
                    action="Authorize Executive Proxy Approval",
                    action_type=ActionType.EXECUTIVE_OVERRIDE,
                    confidence_score=0.96,
                    reasoning="Unblocks vacation delay.",
                    target_owner_role="VP of Engineering",
                    estimated_cost_to_execute=0.0,
                ),
                CandidateRecommendation(
                    action="Raise Single Signer Limit to $50k",
                    action_type=ActionType.PROCESS_BYPASS,
                    confidence_score=0.88,
                    reasoning="Bypasses second approver.",
                    target_owner_role="Finance Director",
                    estimated_cost_to_execute=0.0,
                ),
                CandidateRecommendation(
                    action="Establish Automated Escalation Trigger",
                    action_type=ActionType.STANDARD_FOLLOWUP,
                    confidence_score=0.85,
                    reasoning="Prevents future delay.",
                    target_owner_role="Operations Lead",
                    estimated_cost_to_execute=250.0,
                ),
            ],
            recommended_action="Execute executive proxy approval immediately.",
            reasoning="Administrative absence resolved instantly by proxy.",
        ))

        input_data = {
            "decision_id": "DEC-1001",
            "title": "Cloud Server Budget",
            "department": "Finance",
            "decision_type": "Budget Approval",
            "business_unit": "Cloud Ops",
            "priority": "Critical",
            "sla_total_hours": 48,
            "elapsed_hours": 50.0,
            "risk_score": 8.5,
            "projected_loss_7_days": 40000.0,
            "primary_root_cause": "Process - Approval Vacation",
        }

        response = run_advocate_agent(input_data, agent_instance=agent)

        self.assertEqual(response["status"], "SUCCESS")
        self.assertEqual(response["agent"], "Advocate")
        self.assertEqual(response["data"]["overall_urgency"], "Immediate")
        self.assertEqual(len(response["data"]["top_3_recommendations"]), 3)
        self.assertEqual(response["data"]["top_3_recommendations"][0]["recommendation_id"], "REC-01")
        self.assertEqual(response["data"]["top_3_recommendations"][0]["net_savings"], 40000.0)
        self.assertEqual(response["data"]["top_3_recommendations"][2]["net_savings"], 39750.0)
        self.assertIsNone(response["error"])

    def test_zero_sla_hours_preserved(self):
        agent = AdvocateAgent()
        captured_prompts = []

        def mock_call(prompt: str):
            captured_prompts.append(prompt)
            return AdvocateLLMExtractionResult(
                stakeholders=["Security", "CISO"],
                recommendations=[
                    CandidateRecommendation(
                        action="Emergency Patch Lockdown",
                        action_type=ActionType.EXECUTIVE_OVERRIDE,
                        confidence_score=0.98,
                        reasoning="Zero-day security exploit with 0h SLA requires immediate lockdown.",
                        target_owner_role="CISO",
                        estimated_cost_to_execute=0.0,
                    ),
                    CandidateRecommendation(
                        action="Mobilize Incident Swarm",
                        action_type=ActionType.RESOURCE_REALLOCATION,
                        confidence_score=0.95,
                        reasoning="Swarm engineers to deploy fix.",
                        target_owner_role="Engineering Manager",
                        estimated_cost_to_execute=1000.0,
                    ),
                    CandidateRecommendation(
                        action="Post-Incident Brief",
                        action_type=ActionType.STANDARD_FOLLOWUP,
                        confidence_score=0.90,
                        reasoning="Review and close.",
                        target_owner_role="SecOps Lead",
                        estimated_cost_to_execute=0.0,
                    ),
                ],
                recommended_action="Execute emergency lockdown immediately.",
                reasoning="Zero-hour emergency SLA.",
            )

        agent._call_llm = MagicMock(side_effect=mock_call)

        input_data = {
            "decision_id": "DEC-SEC-01",
            "title": "Zero-Day Exploit Mitigation",
            "department": "IT",
            "decision_type": "Security Incident",
            "business_unit": "InfoSec",
            "priority": "Critical",
            "sla_total_hours": 0,  # Emergency zero-hour SLA
            "elapsed_hours": 2.0,
            "risk_score": 10.0,
            "projected_loss_7_days": 150000.0,
            "primary_root_cause": "Technical - Zero Day Exploit",
        }

        response = run_advocate_agent(input_data, agent_instance=agent)
        self.assertEqual(response["status"], "SUCCESS")
        self.assertTrue(len(captured_prompts) > 0)
        self.assertIn("SLA Total Hours: 0", captured_prompts[0])
        self.assertNotIn("SLA Total Hours: 72", captured_prompts[0])

    def test_process_record_failure_resilience(self):
        agent = AdvocateAgent()
        agent._call_llm = MagicMock(side_effect=RuntimeError("Provider API timeout"))

        input_data = {
            "decision_id": "DEC-9999",
            "risk_score": 7.0,
            "projected_loss_7_days": 20000.0,
            "primary_root_cause": "Vendor - Unresponsive",
        }

        response = run_advocate_agent(input_data, agent_instance=agent)

        self.assertEqual(response["status"], "FAILED")
        self.assertIsNone(response["data"])
        self.assertIn("Provider API timeout", response["error"])

    def test_normalize_input_none_estimated_loss(self):
        agent = AdvocateAgent()
        raw_input = {
            "decision_id": "DEC-NONE-LOSS",
            "title": "Unestimated Decision Loss",
            "estimated_loss": None,  # Explicit None passed upstream
            "risk_score": 4.5,
            "primary_root_cause": "Process - Indecision",
        }
        # Should normalize cleanly without raising TypeError: float() argument must be a string or a real number, not 'NoneType'
        normalized = agent._normalize_input(raw_input)
        self.assertEqual(normalized.projected_loss_7_days, 0.0)
        self.assertEqual(normalized.risk_score, 4.5)

    def test_normalize_input_none_risk_score_and_projected_loss(self):
        agent = AdvocateAgent()
        raw_input = {
            "decision_id": "DEC-NULLS",
            "title": "Null Fields Decision",
            "risk_score": None,  # Explicit None passed upstream
            "projected_loss_7_days": None,  # Explicit None passed upstream
            "estimated_loss": None,
            "primary_root_cause": "Process - Indecision",
        }
        # Should populate fallbacks (risk_score=5.0, projected_loss_7_days=0.0) without Pydantic ValidationError
        normalized = agent._normalize_input(raw_input)
        self.assertEqual(normalized.risk_score, 5.0)
        self.assertEqual(normalized.projected_loss_7_days, 0.0)

    def test_financial_breakdown_none_values_handling(self):
        agent = AdvocateAgent()
        captured_prompts = []

        def mock_call(prompt: str):
            captured_prompts.append(prompt)
            return AdvocateLLMExtractionResult(
                stakeholders=["Finance"],
                recommendations=[
                    CandidateRecommendation(
                        action="Resolve Delay",
                        action_type=ActionType.PROCESS_BYPASS,
                        confidence_score=0.9,
                        reasoning="Reason",
                        target_owner_role="Manager",
                        estimated_cost_to_execute=0.0,
                    ),
                    CandidateRecommendation(
                        action="Escalate Case",
                        action_type=ActionType.STANDARD_FOLLOWUP,
                        confidence_score=0.85,
                        reasoning="Reason",
                        target_owner_role="Lead",
                        estimated_cost_to_execute=0.0,
                    ),
                    CandidateRecommendation(
                        action="Align Stakeholders",
                        action_type=ActionType.STAKEHOLDER_ALIGNMENT,
                        confidence_score=0.80,
                        reasoning="Reason",
                        target_owner_role="VP",
                        estimated_cost_to_execute=0.0,
                    ),
                ],
                recommended_action="Execute immediate resolution.",
                reasoning="Test reasoning.",
            )

        agent._call_llm = MagicMock(side_effect=mock_call)

        input_data = {
            "decision_id": "DEC-NONE-FB",
            "title": "None Financial Breakdown Fields",
            "risk_score": 6.0,
            "projected_loss_7_days": 10000.0,
            "primary_root_cause": "Process - Indecision",
            "financial_breakdown": {
                "revenue_loss": None,
                "SLA_penalty": None,
                "operational_cost": None,
                "customer_churn_cost": None,
            },
        }

        response = run_advocate_agent(input_data, agent_instance=agent)
        self.assertEqual(response["status"], "SUCCESS")
        self.assertTrue(len(captured_prompts) > 0)
        self.assertIn("Revenue Loss: $0.00", captured_prompts[0])
        self.assertIn("SLA Penalty / Fines: $0.00", captured_prompts[0])
        self.assertIn("Operational Triage Cost: $0.00", captured_prompts[0])
        self.assertIn("Customer Churn Exposure: $0.00", captured_prompts[0])

    def test_normalize_input_nested_pydantic_envelope(self):
        agent = AdvocateAgent()
        
        # Simulate an upstream Pydantic envelope like EconomistAgentResponse
        class MockEconomistResponse:
            def model_dump(self):
                return {
                    "decision_id": "DEC-NESTED-99",
                    "status": "SUCCESS",
                    "data": {
                        "risk_score": 8.2,
                        "projected_loss_7_days": 85000.0,
                        "primary_root_cause": "Process - Approval Vacation",
                        "title": "Nested Approval Request",
                    }
                }

        mock_envelope = MockEconomistResponse()
        normalized = agent._normalize_input(mock_envelope)
        
        self.assertEqual(normalized.decision_id, "DEC-NESTED-99")
        self.assertEqual(normalized.risk_score, 8.2)
        self.assertEqual(normalized.projected_loss_7_days, 85000.0)
        self.assertEqual(normalized.primary_root_cause, "Process - Approval Vacation")

    def test_prompt_construction_curly_braces_escaping(self):
        agent = AdvocateAgent()
        captured_prompts = []

        def mock_call(prompt: str):
            captured_prompts.append(prompt)
            return AdvocateLLMExtractionResult(
                stakeholders=["Database Admin", "Infra Lead"],
                recommendations=[
                    CandidateRecommendation(
                        action="Tune Database Connection Pool Limits",
                        action_type=ActionType.RESOURCE_REALLOCATION,
                        confidence_score=0.94,
                        reasoning="Resolve deadlocks",
                        target_owner_role="DBA",
                        estimated_cost_to_execute=0.0,
                    ),
                    CandidateRecommendation(
                        action="Restart Replica Pods",
                        action_type=ActionType.PROCESS_BYPASS,
                        confidence_score=0.88,
                        reasoning="Quick mitigation",
                        target_owner_role="SRE Lead",
                        estimated_cost_to_execute=0.0,
                    ),
                    CandidateRecommendation(
                        action="Upgrade Database Instance Class",
                        action_type=ActionType.RESOURCE_REALLOCATION,
                        confidence_score=0.82,
                        reasoning="Permanent fix",
                        target_owner_role="Cloud Ops",
                        estimated_cost_to_execute=200.0,
                    ),
                ],
                recommended_action="Tune Database Connection Pool Limits",
                reasoning="Resolves critical query contention.",
            )

        agent._call_llm = MagicMock(side_effect=mock_call)

        # Payload containing curly braces formatted like JSON or SQL templates across all string fields
        input_data = {
            "decision_id": "DEC-CURLY-01",
            "title": "Alert: Database error {error_code: 504, msg: 'connection timeout'}",
            "department": "Engineering {Core/DB}",
            "decision_type": "Schema Migration {Tier-1}",
            "business_unit": "FinTech {Global}",
            "priority": "High {P1}",
            "current_owner": "DBA Lead {oncall}",
            "next_escalation": "VP Infra {tier_2}",
            "dependencies": ["Service A {v2.1}", "Queue B {redis}"],
            "raw_content": "Stack trace: SELECT * FROM {table_name} WHERE id = '{user_id}'; {status: 'DEADLOCK'}",
            "risk_score": 9.0,
            "projected_loss_7_days": 50000.0,
            "primary_root_cause": "Technical - Infrastructure Failure",
            "secondary_root_cause": "Process - {Resource Bottleneck}",
        }

        # Should format prompt without raising KeyError
        response = run_advocate_agent(input_data, agent_instance=agent)
        self.assertEqual(response["status"], "SUCCESS")
        self.assertTrue(len(captured_prompts) > 0)
        self.assertIn("Alert: Database error {{error_code: 504, msg: 'connection timeout'}}", captured_prompts[0])
        self.assertIn("SELECT * FROM {{table_name}} WHERE id = '{{user_id}}'", captured_prompts[0])
        self.assertIn("Engineering {{Core/DB}}", captured_prompts[0])
        self.assertIn("Schema Migration {{Tier-1}}", captured_prompts[0])
        self.assertIn("FinTech {{Global}}", captured_prompts[0])
        self.assertIn("High {{P1}}", captured_prompts[0])
        self.assertIn("DBA Lead {{oncall}}", captured_prompts[0])
        self.assertIn("VP Infra {{tier_2}}", captured_prompts[0])
        self.assertIn("Service A {{v2.1}}, Queue B {{redis}}", captured_prompts[0])
        self.assertIn("Process - {{Resource Bottleneck}}", captured_prompts[0])

    def test_recommended_action_short_string_sanitization(self):
        agent = AdvocateAgent()
        
        # LLM returns an ultra-short recommended_action (length < 5)
        def mock_call(prompt: str):
            return AdvocateLLMExtractionResult(
                stakeholders=["Ops"],
                recommendations=[
                    CandidateRecommendation(
                        action="Mitigate Bottleneck",
                        action_type=ActionType.PROCESS_BYPASS,
                        confidence_score=0.90,
                        reasoning="Reason",
                        target_owner_role="Manager",
                        estimated_cost_to_execute=0.0,
                    ),
                    CandidateRecommendation(
                        action="Followup Task",
                        action_type=ActionType.STANDARD_FOLLOWUP,
                        confidence_score=0.85,
                        reasoning="Reason",
                        target_owner_role="Lead",
                        estimated_cost_to_execute=0.0,
                    ),
                    CandidateRecommendation(
                        action="Align Team",
                        action_type=ActionType.STAKEHOLDER_ALIGNMENT,
                        confidence_score=0.80,
                        reasoning="Reason",
                        target_owner_role="Director",
                        estimated_cost_to_execute=0.0,
                    ),
                ],
                recommended_action="Do",  # length < 5
                reasoning="Short test.",
            )

        agent._call_llm = MagicMock(side_effect=mock_call)

        input_data = {
            "decision_id": "DEC-SHORT-ACTION",
            "risk_score": 6.5,
            "projected_loss_7_days": 25000.0,
            "primary_root_cause": "Process - Approval Vacation",
        }

        response = run_advocate_agent(input_data, agent_instance=agent)
        self.assertEqual(response["status"], "SUCCESS")
        self.assertEqual(
            response["data"]["recommended_action"],
            "Execute recommended interventions to resolve Process - Approval Vacation."
        )

    def test_fallback_low_confidence_status_adjustment(self):
        agent = AdvocateAgent()
        
        # LLM returns empty recommendations, triggering fallback templates
        def mock_call(prompt: str):
            return AdvocateLLMExtractionResult(
                stakeholders=["Ops"],
                recommendations=[],  # Empty list forces fallback templates
                recommended_action="Execute emergency fallbacks.",
                reasoning="Fallback reasoning.",
            )

        agent._call_llm = MagicMock(side_effect=mock_call)

        input_data = {
            "decision_id": "DEC-FALLBACK-CONF",
            "risk_score": 7.0,
            "projected_loss_7_days": 10000.0,
            "primary_root_cause": "Process - Indecision",
        }

        response = run_advocate_agent(input_data, agent_instance=agent)
        # With confidence_int = 0 (< 50), status must be LOW_CONFIDENCE
        self.assertEqual(response["status"], "LOW_CONFIDENCE")
        self.assertEqual(response["confidence"], 0)
        recs = response["data"]["top_3_recommendations"]
        self.assertEqual(len(recs), 3)
        for r in recs:
            self.assertEqual(r["confidence_score"], 0.0)


class TestSecurityPIIScrubbing(unittest.TestCase):
    """Test suite for PII masking in security module."""

    def test_mask_pii_entities(self):
        text = "Contact john.doe@acme.corp or call +1-555-019-2834 with API key api_key=sk-proj-1234567890abcdef"
        masked = mask_pii(text)
        self.assertNotIn("john.doe@acme.corp", masked)
        self.assertNotIn("sk-proj-1234567890abcdef", masked)
        self.assertIn("[REDACTED_EMAIL]", masked)
        self.assertIn("[REDACTED_API_KEY]", masked)


if __name__ == "__main__":
    unittest.main()
