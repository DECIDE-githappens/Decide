"""
DECIDE Multi-Agent Governance System - Orchestrator State Definition
=====================================================================
Strict TypedDict state schema with LangGraph Annotated reducers for managing
the end-to-end multi-agent lifecycle across Scout, Economist, Advocate, and Auditor.
"""

from typing import Annotated, TypedDict, List, Dict, Any, Optional, Union
import operator
from decide.core.models import AgentStatus


class DecideOrchestratorState(TypedDict, total=False):
    """
    Central orchestration state schema for the DECIDE LangGraph workflow.
    
    Attributes:
        decision_id: Unique decision identifier (e.g. 'DEC-1015').
        raw_input: Unstructured source text or ticket payload from source connector.
        current_status: Lifecycle execution status (AgentStatus enum or string value).
        current_stage: Current stage of the decision workflow (e.g., 'New', 'Scouted', 'Priced', etc.).
        scout_payload: Output envelope returned by the Scout Agent.
        economist_payload: Output envelope returned by the Economist Agent.
        advocate_payload: Output envelope returned by the Advocate Agent.
        auditor_payload: Output envelope returned by the Auditor Agent.
        human_feedback: Human reviewer input or override payload for human-in-the-loop gates.
        decision_record: Consolidated DECIDE Decision Record adhering to API Contract v2.2 §4.1.
        audit_trail: Append-only list of execution audit summaries recording every node execution.
        errors: Append-only list of error messages capturing any node-level failures.
        metadata: Optional contextual metadata (e.g., connector IDs, elapsed hours, flags).
    """
    decision_id: str
    raw_input: Union[str, Dict[str, Any]]
    current_status: AgentStatus
    current_stage: str
    scout_payload: Optional[Dict[str, Any]]
    economist_payload: Optional[Dict[str, Any]]
    advocate_payload: Optional[Dict[str, Any]]
    auditor_payload: Optional[Dict[str, Any]]
    human_feedback: Optional[Dict[str, Any]]
    decision_record: Optional[Dict[str, Any]]
    audit_trail: Annotated[List[Dict[str, Any]], operator.add]
    errors: Annotated[List[str], operator.add]
    metadata: Optional[Dict[str, Any]]


__all__ = ["DecideOrchestratorState"]
