"""
DECIDE Multi-Agent Governance System - Scout Agent Demonstration
================================================================
Simulates the DECIDE Orchestrator control loop passing unstructured records 
to the Scout Agent and receiving standard API-compliant Decision Envelopes.
"""

import json
from decide_scout_agent.agent import run_scout_agent, ScoutAgent
from decide_scout_agent.models import RawIngestionRecord, SourceMetadata, SourceSystemType


def print_section(title: str):
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def main():
    agent = ScoutAgent()

    # =========================================================================
    # SCENARIO 1: High Priority Cloud Infrastructure Budget Approval (Email)
    # =========================================================================
    print_section("SCENARIO 1: Urgent Cloud Infra Budget Approval Email (SUCCESS)")
    
    email_raw_text = """
    From: sarah.connor@cloudops.internal
    To: finance-approvals@decide.internal
    Date: 2026-08-03T10:15:00Z
    Subject: URGENT: Q3 Cloud Infra Expansion Budget Approval Needed
    
    Hi Team,
    
    We are experiencing rapid traffic growth on our Cloud Ops platform. AWS has provided an 
    expansion quote for our Q3 server fleet. The vendor is getting impatient and notified us 
    that the 20% reserved capacity discount expires on Friday at 5:00 PM EST.
    
    We need immediate Budget Approval for this infrastructure release. 
    Dependencies:
    - InfoSec Review (pending)
    - Vendor Pricing API integration confirmation
    
    Current responsible owner is the Manager, and if not resolved within the 48-hour SLA, 
    please escalate to Senior Manager.
    
    Please reach out to my cell at +1-555-019-2834 or sarah.connor@cloudops.internal if questions.
    
    Best regards,
    Sarah Connor
    Cloud Operations Lead
    """
    
    ingestion_payload_1 = RawIngestionRecord(
        decision_id="DEC-1001",
        raw_content=email_raw_text,
        metadata=SourceMetadata(
            connector_id="conn_email_finance",
            system_type=SourceSystemType.EMAIL,
            external_reference_id="MSG-AWS-EXP-2026",
            sender="sarah.connor@cloudops.internal"
        )
    )

    result_1 = run_scout_agent(ingestion_payload_1, agent_instance=agent)
    print(json.dumps(result_1, indent=2))

    # =========================================================================
    # SCENARIO 2: Ambiguous / Missing Context Ticket (NEED_MORE_INFORMATION)
    # =========================================================================
    print_section("SCENARIO 2: Ambiguous Ticket - Missing Context (NEED_MORE_INFORMATION)")
    
    vague_ticket_text = """
    Ticket #9902: Need some review
    User comments: Something happened with a vendor. Need someone to check.
    """
    
    ingestion_payload_2 = RawIngestionRecord(
        decision_id="DEC-2099",
        raw_content=vague_ticket_text,
        metadata=SourceMetadata(
            connector_id="conn_jira_general",
            system_type=SourceSystemType.TICKETING,
            external_reference_id="TICKET-9902"
        )
    )

    result_2 = run_scout_agent(ingestion_payload_2, agent_instance=agent)
    print(json.dumps(result_2, indent=2))

    # =========================================================================
    # SCENARIO 3: Direct String Ingestion & Error Resilience (FAILED Graceful Handling)
    # =========================================================================
    print_section("SCENARIO 3: Direct String Ingestion (Standard Orchestrator Call)")
    
    direct_email = "URGENT: Emergency Firewall Patch Deployment needed for InfoSec. Critical zero-day exploit detected. SLA is 4 hours. Owner: CISO."
    result_3 = run_scout_agent(direct_email, decision_id="DEC-1004", agent_instance=agent)
    print(json.dumps(result_3, indent=2))


if __name__ == "__main__":
    main()
