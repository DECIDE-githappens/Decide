"""
DECIDE Multi-Agent Governance System - Advocate Agent Demonstration
===================================================================
Simulates the DECIDE Orchestrator pipeline passing Economist decision models to the
Advocate Agent and receiving standard API Contract v2 compliant resolution payloads.
"""

import sys
import os
import json
from pathlib import Path
from unittest.mock import MagicMock
from datetime import datetime, timezone

# Add parent directory to sys.path for standalone script execution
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
    CandidateRecommendation,
    AdvocateLLMExtractionResult,
    AdvocateDecisionInput,
    AdvocateAgentResponse,
)
from decide_advocate_agent.agent import (
    AdvocateAgent,
    run_advocate_agent,
    map_risk_to_urgency,
    calculate_net_savings,
)


def print_section(title: str):
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def main():
    # =========================================================================
    # SCENARIO 1: Immediate Urgency - Critical Approval Vacation (Risk Score = 8.8)
    # =========================================================================
    print_section("SCENARIO 1: Critical Approval Vacation - Immediate Urgency (Risk Score 8.8)")

    mock_agent_1 = AdvocateAgent()
    mock_agent_1._call_llm = MagicMock(return_value=AdvocateLLMExtractionResult(
        stakeholders=["Cloud Infrastructure", "Finance", "VP of Engineering", "General Counsel"],
        recommendations=[
            CandidateRecommendation(
                action="Authorize Interim Executive Proxy Approval via VP of Engineering",
                action_type=ActionType.EXECUTIVE_OVERRIDE,
                confidence_score=0.96,
                reasoning="Bypasses the OOO manager bottleneck by delegating temporary sign-off authority to the VP of Engineering to avoid critical SLA breach.",
                target_owner_role="VP of Engineering",
                estimated_cost_to_execute=0.0
            ),
            CandidateRecommendation(
                action="Temporarily Raise Single-Approver Threshold for Cloud Reserved Capacity",
                action_type=ActionType.PROCESS_BYPASS,
                confidence_score=0.90,
                reasoning="Emergency policy adjustment allowing single-party approval for pre-budgeted cloud infrastructure commitments.",
                target_owner_role="Finance Director",
                estimated_cost_to_execute=0.0
            ),
            CandidateRecommendation(
                action="Establish Automated Emergency Out-of-Office Delegation Routing Protocol",
                action_type=ActionType.STANDARD_FOLLOWUP,
                confidence_score=0.88,
                reasoning="Prevents future pipeline deadlock by enforcing automatic escalation triggers after 24h of approver inactivity.",
                target_owner_role="Operations Lead",
                estimated_cost_to_execute=500.0
            )
        ],
        recommended_action="Immediately execute interim executive proxy approval via VP of Engineering to prevent $68,400 in projected 7-day delay loss.",
        reasoning="Critical delay is purely administrative due to key approver absence. Executive proxy unblocks cloud reservation instantly with zero monetary execution cost."
    ))

    decision_input_1 = AdvocateDecisionInput(
        decision_id="DEC-1001",
        title="Q3 Cloud Infra Expansion Budget Approval Needed",
        department="Finance",
        decision_type="Budget Approval",
        business_unit="Cloud Ops",
        priority="Critical",
        sla_total_hours=48,
        elapsed_hours=52.0,
        current_owner="Senior Director",
        next_escalation="VP of Engineering",
        dependencies=["InfoSec Review", "Legal Review"],
        raw_content="AWS reserved capacity discount expiring in 12 hours. Contract value $150,000. Senior Director is unreachable on leave.",
        risk_score=8.8,
        risk_level="High",
        breach_probability=1.0,
        cost_per_day=9771.43,
        estimated_loss=21171.43,
        projected_loss_3_days=50571.43,
        projected_loss_7_days=68400.00,
        ROI_if_resolved=47228.57,
        primary_root_cause="Process - Approval Vacation",
        secondary_root_cause="Process - Resource Bottleneck",
        financial_breakdown={
            "revenue_loss": 27360.0,
            "SLA_penalty": 10260.0,
            "operational_cost": 23940.0,
            "customer_churn_cost": 6840.0
        }
    )

    response_1 = run_advocate_agent(decision_input_1, agent_instance=mock_agent_1)
    print("Advocate Agent Response Payload (DECIDE API Contract v2):")
    print(json.dumps(response_1, indent=2))

    # =========================================================================
    # SCENARIO 2: High Urgency - Vendor Creative Delay with Contractor Surge Cost ($3,500)
    # =========================================================================
    print_section("SCENARIO 2: Vendor Creative Delay - Execution Cost Clamping & Net Savings Calculation")

    mock_agent_2 = AdvocateAgent()
    mock_agent_2._call_llm = MagicMock(return_value=AdvocateLLMExtractionResult(
        stakeholders=["Marketing", "Product Operations", "Procurement", "VP of Marketing"],
        recommendations=[
            CandidateRecommendation(
                action="Deploy Emergency Contractor Creative Surge Team",
                action_type=ActionType.RESOURCE_REALLOCATION,
                confidence_score=0.92,
                reasoning="Overcomes agency bottleneck by onboarding pre-vetted freelance creative squad to deliver campaign assets within 24 hours.",
                target_owner_role="Head of Creative Production",
                estimated_cost_to_execute=3500.0  # Monetary implementation cost
            ),
            CandidateRecommendation(
                action="Decouple Asset Variants & Launch Phase 1 with Core Brand Templates",
                action_type=ActionType.PROCESS_BYPASS,
                confidence_score=0.88,
                reasoning="Allows primary campaign launch on schedule while secondary localized creatives are finalized.",
                target_owner_role="Campaign Lead",
                estimated_cost_to_execute=0.0
            ),
            CandidateRecommendation(
                action="Issue Formal Vendor SLA Breach Notice & Demand Penalty Credit",
                action_type=ActionType.VENDOR_ESCALATION,
                confidence_score=0.85,
                reasoning="Invokes contract penalty terms against creative agency to offset surge contracting expenses.",
                target_owner_role="Procurement Lead",
                estimated_cost_to_execute=0.0
            )
        ],
        recommended_action="Authorize $3,500 contractor surge capacity to deliver launch creatives immediately, netting $28,500 in avoided delay loss.",
        reasoning="Agency delay threatens global launch date. A minor $3,500 surge investment preserves campaign ROI and prevents top-line revenue decay."
    ))

    decision_input_2 = AdvocateDecisionInput(
        decision_id="DEC-1045",
        title="Q4 Product Launch Creative Campaign Assets",
        department="Marketing",
        decision_type="Campaign Launch",
        business_unit="B2C Consumer",
        priority="High",
        sla_total_hours=72,
        elapsed_hours=48.0,
        current_owner="Brand Manager",
        next_escalation="VP of Marketing",
        dependencies=["Agency Asset Delivery"],
        raw_content="Agency creative deliverables 4 days overdue. Campaign media buy starts in 48 hours.",
        risk_score=6.4,
        risk_level="Medium",
        breach_probability=0.72,
        cost_per_day=4500.0,
        estimated_loss=9000.0,
        projected_loss_3_days=22500.0,
        projected_loss_7_days=32000.0,
        ROI_if_resolved=23000.0,
        primary_root_cause="Vendor - Creative Delay",
        secondary_root_cause="Process - Negotiation Stalled",
        financial_breakdown={
            "revenue_loss": 19200.0,
            "SLA_penalty": 0.0,
            "operational_cost": 4800.0,
            "customer_churn_cost": 8000.0
        }
    )

    response_2 = run_advocate_agent(decision_input_2, agent_instance=mock_agent_2)
    print("Advocate Agent Response Payload (DECIDE API Contract v2):")
    print(json.dumps(response_2, indent=2))

    # =========================================================================
    # SCENARIO 3: Error Resilience - Graceful Failure Handling
    # =========================================================================
    print_section("SCENARIO 3: Error Resilience - Real Execution Without API Key (Graceful FAILED Status)")

    unconfigured_agent = AdvocateAgent()
    response_3 = run_advocate_agent(decision_input_1, agent_instance=unconfigured_agent)
    print("Graceful Failure Envelope:")
    print(json.dumps(response_3, indent=2))


if __name__ == "__main__":
    main()
