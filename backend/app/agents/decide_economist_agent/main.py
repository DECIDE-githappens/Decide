"""
DECIDE Multi-Agent Governance System - Economist Agent Demonstration
====================================================================
Simulates the DECIDE Orchestrator loop passing Decision Records to the
Economist Agent and receiving standard API-compliant Risk & Financial modeling envelopes.
"""

import json
from unittest.mock import MagicMock
from datetime import datetime, timezone

from decide_economist_agent.models import (
    DecisionRecordInput,
    RootCauseEnum,
    RiskLevelEnum,
    EconomistLLMExtractionResult,
)
from decide_economist_agent.agent import EconomistAgent, run_economist_agent, calculate_economist_metrics


def print_section(title: str):
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def main():
    agent = EconomistAgent()

    # =========================================================================
    # SCENARIO 1: Critical Compliance Audit Breached Decision (Continuous Math Simulation)
    # =========================================================================
    print_section("SCENARIO 1: Critical Compliance Audit - Breached SLA (Deterministic Math Verification)")

    # Simulate mathematical calculus directly
    elapsed_hrs = 74.0
    sla_hrs = 72.0
    priority = "Critical"
    base_cost = 25000.0  # Compliance Audit Critical Override
    
    math_results = calculate_economist_metrics(
        elapsed_hours=elapsed_hrs,
        sla_total_hours=sla_hrs,
        priority=priority,
        base_cost=base_cost
    )
    print("Direct Calculus Engine Metrics:")
    print(json.dumps(math_results, indent=2))

    # =========================================================================
    # SCENARIO 2: Mocked AI LLM Extraction Pipeline (High Priority Cloud Infra Budget)
    # =========================================================================
    print_section("SCENARIO 2: Cloud Infra Budget Approval - Dynamic Deal Size Extraction ($150,000)")

    mock_agent = EconomistAgent()
    mock_agent._call_llm = MagicMock(return_value=EconomistLLMExtractionResult(
        explicit_base_cost=150000.0,
        primary_root_cause=RootCauseEnum.EXTERNAL_LEGAL_REVIEW_DELAY,
        secondary_root_cause=RootCauseEnum.PROCESS_RESOURCE_BOTTLENECK,
        root_cause_detail="Contract redlines delayed in external legal backlog; Cloud Ops team overloaded.",
        business_risk=RiskLevelEnum.HIGH,
        compliance_risk=RiskLevelEnum.LOW,
        reputation_risk=RiskLevelEnum.MEDIUM,
        prediction_confidence=0.96,
        revenue_loss_share=0.55,
        sla_penalty_amount=5000.0,
        reasoning="Vendor discount expiring soon. Delay threatens Q3 expansion timeline and risks standard SLA breach."
    ))

    decision_input_1 = DecisionRecordInput(
        decision_id="DEC-1001",
        title="Q3 Cloud Infra Expansion Budget Approval Needed",
        department="Finance",
        decision_type="Budget Approval",
        business_unit="Cloud Ops",
        priority="High",
        sla_total_hours=48,
        elapsed_hours=36.0,
        raw_content="AWS reserved capacity discount expiring in 12 hours. Total contract value is $150,000. Legal review still pending.",
        dependencies=["InfoSec Review", "Legal Review"],
        current_owner="Manager",
        next_escalation="Senior Manager"
    )

    response_1 = run_economist_agent(decision_input_1, agent_instance=mock_agent)
    print("Economist Agent Response Payload (PATCH /v1/decisions/DEC-1001):")
    print(json.dumps(response_1, indent=2))

    # =========================================================================
    # SCENARIO 3: Medium Priority Vendor Selection with Fallback Base Matrix ($500/day)
    # =========================================================================
    print_section("SCENARIO 3: Vendor Evaluation - Fallback Baseline Cost ($500/day)")

    mock_agent_2 = EconomistAgent()
    mock_agent_2._call_llm = MagicMock(return_value=EconomistLLMExtractionResult(
        explicit_base_cost=None,  # No explicit cost in text -> triggers BASE_COST_MATRIX
        primary_root_cause=RootCauseEnum.VENDOR_UNRESPONSIVE,
        secondary_root_cause=RootCauseEnum.DATA_MISSING_DOCUMENTATION,
        root_cause_detail="Vendor RFP response delayed; missing SOC2 compliance paperwork.",
        business_risk=RiskLevelEnum.MEDIUM,
        compliance_risk=RiskLevelEnum.LOW,
        reputation_risk=RiskLevelEnum.LOW,
        prediction_confidence=0.92,
        revenue_loss_share=0.30,
        sla_penalty_amount=0.0,
        reasoning="Non-critical supplier selection stalled awaiting vendor documentation."
    ))

    decision_input_2 = DecisionRecordInput(
        decision_id="DEC-1042",
        title="CRM Tool Vendor Renewal RFP",
        department="Sales",
        decision_type="Vendor Selection",
        business_unit="B2B Sales",
        priority="Medium",
        sla_total_hours=120,
        elapsed_hours=60.0,
        raw_content="Vendor has not provided updated pricing sheet. Missing technical SOC2 report.",
        dependencies=["Vendor Pricing API"]
    )

    response_2 = run_economist_agent(decision_input_2, agent_instance=mock_agent_2)
    print("Economist Agent Response Payload (PATCH /v1/decisions/DEC-1042):")
    print(json.dumps(response_2, indent=2))

    # =========================================================================
    # SCENARIO 4: Error Resilience (Unconfigured Provider / LLM Failure Graceful Envelope)
    # =========================================================================
    print_section("SCENARIO 4: Real LLM Execution Without API Key (FAILED Status Resilience)")

    unconfigured_agent = EconomistAgent()
    response_3 = run_economist_agent(decision_input_2, agent_instance=unconfigured_agent)
    print("Graceful Failure Envelope:")
    print(json.dumps(response_3, indent=2))


if __name__ == "__main__":
    main()
