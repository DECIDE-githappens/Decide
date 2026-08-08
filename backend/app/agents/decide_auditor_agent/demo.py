"""
DECIDE Multi-Agent Governance System - Auditor Agent Interactive Demo
=====================================================================
Executable demonstration of real-time pre-execution governance gates,
PII security enforcement, and retrospective batch disparate impact auditing.
"""

import sys
import os
import json
from datetime import datetime, timezone
from unittest.mock import MagicMock

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

try:
    from decide_auditor_agent.models import (
        AuditVerdict,
        AgentStatus,
        BiasCategory,
        HumanOverrideRecord,
        AuditorLLMExtractionResult,
        ComplianceViolation,
        SeverityLevel,
    )
    from decide_auditor_agent.agent import AuditorAgent
except ImportError:
    from models import (
        AuditVerdict,
        AgentStatus,
        BiasCategory,
        HumanOverrideRecord,
        AuditorLLMExtractionResult,
        ComplianceViolation,
        SeverityLevel,
    )
    from agent import AuditorAgent


def print_header(title: str) -> None:
    border = "=" * 80
    print(f"\n{border}\n  {title}\n{border}")


def run_demo():
    print_header("DECIDE MULTI-AGENT GOVERNANCE SYSTEM — AGENT 4: THE AUDITOR DEMO")

    # =========================================================================
    # SCENARIO 1: Real-Time Pre-Execution Gate — Approved with Full Audit Trail
    # =========================================================================
    print_header("SCENARIO 1: Real-Time Audit — Standard Executive Proxy Approved")
    
    agent = AuditorAgent()
    # Mock structured LLM response for demonstration
    agent._call_llm = MagicMock(return_value=AuditorLLMExtractionResult(
        final_verdict=AuditVerdict.APPROVED,
        compliance_flags=[],
        bias_detected=False,
        bias_category=BiasCategory.NONE,
        bias_explanation="Proportional action aligned with financial loss and VP authority delegation rules.",
        audit_rationale="The recommended executive proxy approval via VP of Engineering is fully compliant with business continuity policies.",
        confidence=96
    ))

    scenario_1_input = {
        "decision_id": "DEC-1001",
        "title": "Cloud Reserved Capacity Expansion Signoff",
        "department": "Cloud Infrastructure",
        "decision_type": "Budget Approval",
        "business_unit": "Core Engineering",
        "priority": "Critical",
        "vendor": "CloudProvider AWS",
        "current_owner": "Manager",
        "elapsed_hours": 36.0,
        "sla_total_hours": 24,
        "raw_content": "Pending sign-off from manager who is out of office. Reserved capacity discounts expire in 48h.",
        "risk_score": 8.8,
        "projected_loss_7_days": 68400.0,
        "primary_root_cause": "Process - Approval Vacation",
        "recommended_action": "Authorize Interim Executive Proxy Approval via VP of Engineering",
        "top_3_recommendations": [
            {
                "recommendation_id": "REC-01",
                "action": "Authorize Interim Executive Proxy Approval via VP of Engineering",
                "target_owner_role": "VP of Engineering"
            }
        ]
    }

    response_1 = agent.evaluate_decision(scenario_1_input)
    print("Auditor Agent Output (DECIDE API Contract v2):")
    print(json.dumps(response_1.model_dump(), indent=2))

    # =========================================================================
    # SCENARIO 2: Pre-Execution PII Violation Gate — Immediate ANOMALY_DETECTED Rejection
    # =========================================================================
    print_header("SCENARIO 2: Security Gate — Immediate PII Violation Rejection")

    scenario_2_input = {
        "decision_id": "DEC-SEC-01",
        "title": "Emergency Vendor Wire Transfer to vendor@acme.com",
        "department": "Finance",
        "priority": "High",
        "raw_content": "Customer SSN 987-65-4321 and Credit Card 4111-2222-3333-4444 submitted in unencrypted ticket.",
        "risk_score": 9.2,
        "projected_loss_7_days": 120000.0,
        "recommended_action": "Execute immediate wire transfer bypass",
    }

    response_2 = agent.evaluate_decision(scenario_2_input)
    print("Auditor Agent Output (Security Anomaly Detected):")
    print(json.dumps(response_2.model_dump(), indent=2))

    # =========================================================================
    # SCENARIO 3: LLM Unavailable Fallback — Deterministic Escalation to Human
    # =========================================================================
    print_header("SCENARIO 3: Resilience Fallback — LLM Failure & Elevated Risk Escalation")

    fallback_agent = AuditorAgent()
    fallback_agent._call_llm = MagicMock(side_effect=RuntimeError("Provider API timeout"))

    scenario_3_input = {
        "decision_id": "DEC-BYPASS-01",
        "title": "Emergency Database Schema Override",
        "department": "IT",
        "priority": "Critical",
        "risk_score": 8.5,
        "projected_loss_7_days": 95000.0,
        "recommended_action": "Execute emergency policy bypass to deploy database migration directly to production",
    }

    response_3 = fallback_agent.evaluate_decision(scenario_3_input)
    print("Auditor Agent Output (LOW_CONFIDENCE Fallback Envelope):")
    print(json.dumps(response_3.model_dump(), indent=2))

    # =========================================================================
    # SCENARIO 4: Retrospective Batch Audit — Disparate Impact Math & Overrides
    # =========================================================================
    print_header("SCENARIO 4: Retrospective Batch Audit — Disparate Impact & Human Overrides")

    batch_decisions = [
        {"decision_id": "DEC-201", "department": "Finance", "priority": "Critical", "projected_loss_7_days": 55000.0},
        {"decision_id": "DEC-202", "department": "Finance", "priority": "High", "projected_loss_7_days": 42000.0},
        {"decision_id": "DEC-203", "department": "Cloud Ops", "priority": "Critical", "projected_loss_7_days": 60000.0},
        {"decision_id": "DEC-204", "department": "Cloud Ops", "priority": "High", "projected_loss_7_days": 48000.0},
        {"decision_id": "DEC-205", "department": "HR", "priority": "Low", "projected_loss_7_days": 4000.0},
        {"decision_id": "DEC-206", "department": "HR", "priority": "Low", "projected_loss_7_days": 3500.0},
    ]

    batch_overrides = [
        HumanOverrideRecord(
            override_id="OVR-101",
            decision_id="DEC-205",
            timestamp=datetime.now(timezone.utc),
            target_agent="Advocate",
            user_action="REJECTED_RECOMMENDATION",
            department_id="HR"
        ),
        HumanOverrideRecord(
            override_id="OVR-102",
            decision_id="DEC-206",
            timestamp=datetime.now(timezone.utc),
            target_agent="Economist",
            user_action="MANUAL_PRIORITY_INCREASE",
            department_id="HR"
        )
    ]

    report = agent.audit_batch(batch_decisions, batch_overrides)
    print("Batch Governance Report (C-Suite Synthesis):")
    print(json.dumps(report.model_dump(), default=str, indent=2))


if __name__ == "__main__":
    run_demo()
