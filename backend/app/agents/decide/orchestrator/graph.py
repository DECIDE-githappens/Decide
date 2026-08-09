"""
DECIDE Multi-Agent Governance System - Core LangGraph Orchestrator (graph.py)
=============================================================================
This module implements the production-grade, state-driven orchestration graph 
for the DECIDE (Decision Engine for Cognitive Impact & Delay Economics) platform.

The workflow coordinates four specialized AI agents in a continuous, observable lifecycle:
  1. Scout Agent: Ingests unstructured inputs, identifies decision bottlenecks, extracts SLA and metadata.
  2. Economist Agent: Calculates continuous Cost of Delay (CoD), breach probability, and financial risk breakdown.
  3. Advocate Agent: Generates actionable, prioritized recommendations and maps urgency.
  4. Auditor Agent: Pre-execution governance gate evaluating regulatory compliance, fairness, and bias.
  5. Human-in-the-Loop Node: Handles human overrides, approvals, and resolution state tracking.

Architecture:
  - Utilizes LangGraph's StateGraph initialized with `DecideOrchestratorState`.
  - Immutable state transitions via dictionary update returns.
  - Comprehensive execution logging appended to `audit_trail`.
  - Resilient error handling capturing tracebacks into `errors` and routing to fallback states.
  - Fully typed to pass `mypy --strict`.
"""

import os
import sys
import logging
import traceback
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Union, cast

from langgraph.graph import END, START, StateGraph

# Configure Module Logger
logger = logging.getLogger("DECIDE.Orchestrator.Graph")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("[%(asctime)s] [%(levelname)s] [DECIDE.Graph] %(message)s")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

from langgraph.graph import END, START, StateGraph
from decide.orchestrator.state import DecideOrchestratorState
from decide.core.models import AgentStatus, AuditVerdict
from decide.agents.scout import run_scout_agent
from decide.agents.economist import run_economist_agent
from decide.agents.advocate import run_advocate_agent
from decide.agents.auditor import run_auditor_agent


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        if val is None or str(val).strip() == "":
            return default
        return float(val)
    except (ValueError, TypeError):
        return default

def _opt_float(val: Any) -> Optional[float]:
    try:
        if val is None or str(val).strip() == "":
            return None
        return float(val)
    except (ValueError, TypeError):
        return None

def _safe_int(val: Any, default: int = 0) -> int:
    try:
        if val is None or str(val).strip() == "":
            return default
        return int(float(val))
    except (ValueError, TypeError):
        return default

def _opt_int(val: Any) -> Optional[int]:
    try:
        if val is None or str(val).strip() == "":
            return None
        return int(float(val))
    except (ValueError, TypeError):
        return None


def _is_valid_string(val: Any) -> bool:
    if not isinstance(val, str):
        return val is not None
    v = val.strip().lower()
    return bool(v and v not in ["pending", "unknown", "none", "n/a", "null", "pending analysis"])

def has_valid_scout_state(record: Dict[str, Any]) -> bool:
    return bool(
        _is_valid_string(record.get("title")) and 
        record.get("title") != "Pending Decision Extraction" and 
        _is_valid_string(record.get("department")) and 
        _is_valid_string(record.get("priority"))
    )

def has_valid_economist_state(record: Dict[str, Any]) -> bool:
    rc = record.get("primary_root_cause")
    rc_valid = _is_valid_string(rc) or (isinstance(rc, str) and rc.strip().lower() == "none")
    return (
        record.get("risk_score") is not None and 
        _is_valid_string(record.get("risk_level")) and 
        record.get("estimated_loss") is not None and
        rc_valid
    )

def has_valid_advocate_state(record: Dict[str, Any]) -> bool:
    recs = record.get("top_3_recommendations")
    action = record.get("recommended_action")
    return bool(
        recs and isinstance(recs, list) and len(recs) == 3 and
        _is_valid_string(action)
    )

def has_valid_auditor_state(record: Dict[str, Any]) -> bool:
    return (
        record.get("fairness_flag") is not None and
        _is_valid_string(record.get("audit_notes"))
    )



# ---------------------------------------------------------------------------
# Helper Utility: Consolidated Decision Record Synthesizer
# ---------------------------------------------------------------------------
def synthesize_decision_record(
    state: DecideOrchestratorState,
    stage: str,
    status: AgentStatus,
) -> Dict[str, Any]:
    """
    Constructs or updates the single-source-of-truth DECIDE Decision Record adhering
    strictly to DECIDE API Contract v2.2 §4.1.

    Args:
        state: Current immutable orchestrator state.
        stage: Target workflow stage description (e.g. 'Scouted', 'Priced', 'Completed').
        status: Current AgentStatus.

    Returns:
        A fully-populated dictionary matching the Decision Record schema.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    scout_out: Dict[str, Any] = {}
    if state.get("scout_payload") and isinstance(state["scout_payload"], dict):
        scout_out = state["scout_payload"].get("output") or {}

    economist_out: Dict[str, Any] = {}
    if state.get("economist_payload") and isinstance(state["economist_payload"], dict):
        economist_out = state["economist_payload"].get("output") or {}

    advocate_data: Dict[str, Any] = {}
    if state.get("advocate_payload") and isinstance(state["advocate_payload"], dict):
        advocate_data = state["advocate_payload"].get("data") or {}

    auditor_data: Dict[str, Any] = {}
    if state.get("auditor_payload") and isinstance(state["auditor_payload"], dict):
        auditor_data = state["auditor_payload"].get("data") or {}

    existing_record: Dict[str, Any] = state.get("decision_record") or {}
    meta: Dict[str, Any] = state.get("metadata") or {}

    scout_payload = state.get("scout_payload")
    scout_payload_id = str(scout_payload.get("decision_id")) if isinstance(scout_payload, dict) and scout_payload.get("decision_id") else None

    decision_id: str = (
        state.get("decision_id")
        or existing_record.get("decision_id")
        or scout_payload_id
        or f"DEC-{now_utc.replace(':', '').replace('-', '')[:8]}"
    )

    sla_total: int = _safe_int(scout_out.get("sla_total_hours") or existing_record.get("sla_total_hours"), 72)
    elapsed: float = _safe_float(meta.get("elapsed_hours") or existing_record.get("elapsed_hours"), 0.0)
    remaining: float = max(0.0, sla_total - elapsed)
    breached: bool = elapsed > sla_total
    days_pending: int = int(elapsed // 24) if not existing_record.get("resolved") else 0

    # Stakeholder normalization
    stakeholders: List[Dict[str, str]] = []
    raw_stakeholders = advocate_data.get("stakeholders") or existing_record.get("stakeholders") or []
    for s in raw_stakeholders:
        if isinstance(s, dict):
            stakeholders.append({"role": str(s.get("role", "")), "status": str(s.get("status", "Approved"))})
        elif isinstance(s, str):
            stakeholders.append({"role": s, "status": "Approved"})

    # Recommendations normalization
    top_3_recs: List[Dict[str, Any]] = []
    raw_recs = advocate_data.get("top_3_recommendations") or existing_record.get("top_3_recommendations") or []
    for r in raw_recs:
        if isinstance(r, dict):
            top_3_recs.append(
                {
                    "action": r.get("action", ""),
                    "confidence": _safe_float(r.get("confidence_score") or r.get("confidence"), 0.9),
                    "reason": r.get("reasoning") or r.get("reason", ""),
                }
            )

    rec_action: str = (
        advocate_data.get("recommended_action")
        or existing_record.get("recommended_action")
        or (top_3_recs[0]["action"] if top_3_recs else "")
    )

    action_reason: str = (
        advocate_data.get("recommended_action")
        or existing_record.get("action_reason")
        or (top_3_recs[0]["reason"] if top_3_recs else "")
    )

    # Risk & Financials
    fin_breakdown: Dict[str, float] = {
        "revenue_loss": 0.0,
        "SLA_penalty": 0.0,
        "operational_cost": 0.0,
        "customer_churn_cost": 0.0,
    }
    raw_fin = economist_out.get("financial_breakdown") or existing_record.get("financial_breakdown") or {}
    if isinstance(raw_fin, dict):
        for k in fin_breakdown:
            if k in raw_fin and raw_fin[k] is not None:
                fin_breakdown[k] = _safe_float(raw_fin[k])

    # Governance checks
    fairness_flag: bool = False
    bias_check = auditor_data.get("bias_check") or {}
    if isinstance(bias_check, dict) and bias_check.get("bias_detected"):
        fairness_flag = True
    elif existing_record.get("fairness_flag"):
        fairness_flag = True

    audit_notes: str = (
        auditor_data.get("audit_rationale")
        or existing_record.get("audit_notes")
        or "Standard multi-agent lifecycle verification."
    )

    record: Dict[str, Any] = {
        # Core identity & routing
        "decision_id": decision_id,
        "title": scout_out.get("title") or existing_record.get("title") or "Pending Decision Extraction",
        "department": scout_out.get("department") or existing_record.get("department") or "Operations",
        "decision_type": scout_out.get("decision_type") or existing_record.get("decision_type") or "Other",
        "business_unit": scout_out.get("business_unit") or existing_record.get("business_unit") or "Corporate",
        "priority": scout_out.get("priority") or existing_record.get("priority") or "Medium",
        # Lifecycle & SLA
        "created_date": existing_record.get("created_date") or now_utc,
        "last_updated": now_utc,
        "current_stage": stage,
        "current_owner": scout_out.get("current_owner") or existing_record.get("current_owner"),
        "next_escalation": scout_out.get("next_escalation") or existing_record.get("next_escalation"),
        "sla_total_hours": sla_total,
        "elapsed_hours": elapsed,
        "remaining_hours": remaining,
        "breached": breached,
        "days_pending": days_pending,
        "delay_reason": economist_out.get("primary_root_cause") or existing_record.get("delay_reason") or "None",
        "dependencies": scout_out.get("dependencies") or existing_record.get("dependencies") or [],
        # Risk & financial modeling
        "breach_probability": _opt_float(economist_out.get("breach_probability") or existing_record.get("breach_probability")),
        "risk_score": _safe_int(economist_out.get("risk_score") or existing_record.get("risk_score"), 0),
        "risk_level": economist_out.get("risk_level") or existing_out_level(existing_record) or "Low",
        "business_risk": economist_out.get("business_risk") or existing_record.get("business_risk") or "Low",
        "compliance_risk": economist_out.get("compliance_risk") or existing_record.get("compliance_risk") or "Low",
        "reputation_risk": economist_out.get("reputation_risk") or existing_record.get("reputation_risk") or "Low",
        "prediction_confidence": _opt_float(economist_out.get("prediction_confidence") or existing_record.get("prediction_confidence")),
        "cost_per_day": _safe_float(economist_out.get("cost_per_day") or existing_record.get("cost_per_day"), 0.0),
        "cost_of_delay_per_day": _safe_float(economist_out.get("cost_of_delay_per_day") or existing_record.get("cost_of_delay_per_day"), 0.0),
        "estimated_loss": _safe_float(economist_out.get("estimated_loss") or existing_record.get("estimated_loss"), 0.0),
        "projected_loss_3_days": _safe_float(economist_out.get("projected_loss_3_days") or existing_record.get("projected_loss_3_days"), 0.0),
        "projected_loss_7_days": _safe_float(economist_out.get("projected_loss_7_days") or existing_record.get("projected_loss_7_days"), 0.0),
        "financial_breakdown": fin_breakdown,
        "ROI_if_resolved": _opt_float(economist_out.get("ROI_if_resolved") or existing_record.get("ROI_if_resolved")),
        "primary_root_cause": economist_out.get("primary_root_cause") or existing_record.get("primary_root_cause") or "None",
        "secondary_root_cause": economist_out.get("secondary_root_cause") or existing_record.get("secondary_root_cause") or "None",
        # Stakeholders & recommendations
        "stakeholders": stakeholders,
        "top_3_recommendations": top_3_recs,
        "recommended_action": rec_action,
        "action_reason": action_reason,
        # Resolution (Human-in-the-Loop)
        "action_taken": existing_record.get("action_taken"),
        "resolved": bool(existing_record.get("resolved", False)),
        "resolution_time_hours": _opt_float(existing_record.get("resolution_time_hours")),
        "actual_loss": _opt_float(existing_record.get("actual_loss")),
        "loss_saved": _opt_float(existing_record.get("loss_saved")),
        "human_override": bool(existing_record.get("human_override", False)),
        "override_reason": existing_record.get("override_reason"),
        # Governance
        "fairness_flag": fairness_flag,
        "audit_notes": audit_notes,
    }
    return record


def existing_out_level(rec: Dict[str, Any]) -> str:
    """Safe extractor for existing risk level."""
    val = rec.get("risk_level")
    return str(val) if val is not None else "Low"


# ---------------------------------------------------------------------------
# Node 1: Scout Agent Node
# ---------------------------------------------------------------------------
def scout_node(state: DecideOrchestratorState) -> Dict[str, Any]:
    """
    Executes the Scout Agent node to ingest raw context and detect decisions.

    Responsibilities:
      - Reads unstructured input context from `state['raw_input']` or connector metadata.
      - Invokes `run_scout_agent` to extract SLA, priority, department, and blocker dependencies.
      - Immutably updates `scout_payload`, `decision_id`, `current_status`, and `current_stage`.
      - Appends a structured audit event to `audit_trail`.
      - Captures unexpected pipeline failures into `errors` and transitions status to `FAILED`.

    Args:
        state: Current graph state.

    Returns:
        Dictionary of state updates.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    raw_input: Union[str, Dict[str, Any]] = state.get("raw_input", "")
    decision_id: Optional[str] = state.get("decision_id")

    logger.info(f"[Scout Node] Ingesting context for Decision ID: {decision_id or 'Auto-Detect'}")

    if state.get("decision_record"):
        existing_record = state.get("decision_record", {})
        if has_valid_scout_state(existing_record):
            logger.info(f"[Scout Node] [REUSE] Bypassing Scout execution. Using existing valid state.")
            # Synthesize scout_payload so downstream nodes can use it
            reused_payload = {
                "decision_id": decision_id or existing_record.get("decision_id"),
                "status": "SUCCESS",
                "output": {
                    "title": existing_record.get("title"),
                    "department": existing_record.get("department"),
                    "decision_type": existing_record.get("decision_type"),
                    "business_unit": existing_record.get("business_unit"),
                    "priority": existing_record.get("priority"),
                    "sla_total_hours": existing_record.get("sla_total_hours"),
                    "dependencies": existing_record.get("dependencies"),
                    "current_owner": existing_record.get("current_owner"),
                    "next_escalation": existing_record.get("next_escalation"),
                }
            }
            
            # Identify current pipeline stage
            current_stage = "Scouted"
            if not has_valid_economist_state(existing_record):
                current_stage = "Economist Pending"
            elif not has_valid_advocate_state(existing_record):
                current_stage = "Advocate Pending"
            elif not has_valid_auditor_state(existing_record):
                current_stage = "Audit Pending"
            else:
                current_stage = "Completed"

            return {
                "decision_id": decision_id or existing_record.get("decision_id"),
                "scout_payload": reused_payload,
                "current_status": AgentStatus.SUCCESS,
                "current_stage": current_stage,
                "decision_record": existing_record,
            }
        else:
            logger.info(f"[Scout Node] [EXECUTE] Executing Scout.")

    try:
        response: Dict[str, Any] = run_scout_agent(
            input_data=raw_input,
            decision_id=decision_id,
        )

        resp_status_str = str(response.get("status", AgentStatus.SUCCESS.value))
        resolved_decision_id = str(response.get("decision_id") or decision_id or "DEC-UNKNOWN")
        confidence_val = _safe_int(response.get("confidence"), 100)
        reasoning_text = str(response.get("reasoning", "Scout completed context extraction."))

        # Map response status to AgentStatus enum
        try:
            status_enum = AgentStatus(resp_status_str)
        except ValueError:
            status_enum = AgentStatus.SUCCESS if resp_status_str == "SUCCESS" else AgentStatus.FAILED

        if status_enum == AgentStatus.FAILED:
            error_msg = f"Scout Agent failed extraction: {reasoning_text}"
            logger.error(f"[Scout Node] {error_msg}")
            audit_entry: Dict[str, Any] = {
                "step": "scout",
                "agent": "Scout",
                "status": AgentStatus.FAILED.value,
                "timestamp": now_utc,
                "summary": error_msg,
                "confidence": confidence_val,
            }
            return {
                "decision_id": resolved_decision_id,
                "scout_payload": response,
                "current_status": AgentStatus.FAILED,
                "current_stage": "Failed",
                "audit_trail": [audit_entry],
                "errors": [error_msg],
            }

        # Successful / Info Needed / Low Confidence extraction
        stage_name = "Scouted"
        if status_enum == AgentStatus.NEED_MORE_INFORMATION:
            stage_name = "Pending Information"
        elif status_enum == AgentStatus.LOW_CONFIDENCE:
            stage_name = "Low Confidence Scout"

        audit_entry = {
            "step": "scout",
            "agent": "Scout",
            "status": status_enum.value,
            "timestamp": now_utc,
            "summary": reasoning_text,
            "confidence": confidence_val,
        }

        # Build intermediate Decision Record
        updated_state = dict(state)
        updated_state["decision_id"] = resolved_decision_id
        updated_state["scout_payload"] = response
        intermediate_record = synthesize_decision_record(
            cast(DecideOrchestratorState, updated_state),
            stage=stage_name,
            status=status_enum,
        )

        logger.info(
            f"[Scout Node] Extracted decision '{intermediate_record.get('title')}' "
            f"[Dept: {intermediate_record.get('department')}, Status: {status_enum.value}]"
        )

        return {
            "decision_id": resolved_decision_id,
            "scout_payload": response,
            "current_status": status_enum,
            "current_stage": stage_name,
            "decision_record": intermediate_record,
            "audit_trail": [audit_entry],
        }

    except Exception as exc:
        err_msg = f"Unhandled Exception in scout_node: {type(exc).__name__} - {str(exc)}"
        logger.critical(f"[Scout Node] {err_msg}\n{traceback.format_exc()}")
        audit_entry = {
            "step": "scout",
            "agent": "Scout",
            "status": AgentStatus.FAILED.value,
            "timestamp": now_utc,
            "summary": err_msg,
            "confidence": 0,
        }
        return {
            "current_status": AgentStatus.FAILED,
            "current_stage": "Failed",
            "audit_trail": [audit_entry],
            "errors": [err_msg],
        }


# ---------------------------------------------------------------------------
# Node 2: Economist Agent Node
# ---------------------------------------------------------------------------
def economist_node(state: DecideOrchestratorState) -> Dict[str, Any]:
    """
    Executes the Economist Agent node for delay pricing and financial risk modeling.

    Responsibilities:
      - Consumes Scout extraction payload and decision metadata.
      - Calculates continuous Cost of Delay (CoD), SLA breach probability, and 3/7 day loss projections.
      - Classifies root cause according to DECIDE RootCauseEnum taxonomy.
      - Immutably updates `economist_payload`, `current_status`, and `current_stage`.
      - Appends a structured audit event to `audit_trail`.
      - Captures failures into `errors` and transitions status to `FAILED`.

    Args:
        state: Current graph state.

    Returns:
        Dictionary of state updates.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    scout_out: Dict[str, Any] = {}
    if state.get("scout_payload") and isinstance(state["scout_payload"], dict):
        scout_out = state["scout_payload"].get("output") or {}

    decision_id: str = state.get("decision_id") or "DEC-UNKNOWN"
    meta: Dict[str, Any] = state.get("metadata") or {}
    elapsed_hours: float = _safe_float(meta.get("elapsed_hours"), 0.0)

    logger.info(f"[Economist Node] Pricing delay economics for Decision ID: {decision_id}")

    import json
    raw_input_val = state.get("raw_input", "")
    if isinstance(raw_input_val, dict):
        raw_content_str = json.dumps(raw_input_val)
    else:
        raw_content_str = str(raw_input_val)

    # Prepare normalized input payload for Economist
    decision_input: Dict[str, Any] = {
        "decision_id": decision_id,
        "title": scout_out.get("title", "Untitled Decision"),
        "department": scout_out.get("department", "Operations"),
        "decision_type": scout_out.get("decision_type", "Other"),
        "business_unit": scout_out.get("business_unit", "Corporate"),
        "priority": scout_out.get("priority", "Medium"),
        "sla_total_hours": _safe_int(scout_out.get("sla_total_hours"), 72),
        "elapsed_hours": elapsed_hours,
        "raw_content": raw_content_str,
        "dependencies": scout_out.get("dependencies", []),
        "current_owner": scout_out.get("current_owner"),
        "next_escalation": scout_out.get("next_escalation"),
    }

    if state.get("decision_record"):
        existing_record = state.get("decision_record", {})
        if has_valid_economist_state(existing_record):
            logger.info(f"[Economist Node] [REUSE] Bypassing execution. Using existing valid state.")
            reused_payload = {
                "status": "SUCCESS",
                "output": {
                    "breach_probability": existing_record.get("breach_probability"),
                    "risk_score": existing_record.get("risk_score"),
                    "risk_level": existing_record.get("risk_level"),
                    "business_risk": existing_record.get("business_risk"),
                    "compliance_risk": existing_record.get("compliance_risk"),
                    "reputation_risk": existing_record.get("reputation_risk"),
                    "prediction_confidence": existing_record.get("prediction_confidence"),
                    "cost_per_day": existing_record.get("cost_per_day"),
                    "estimated_loss": existing_record.get("estimated_loss"),
                    "projected_loss_3_days": existing_record.get("projected_loss_3_days"),
                    "projected_loss_7_days": existing_record.get("projected_loss_7_days"),
                    "financial_breakdown": existing_record.get("financial_breakdown"),
                    "ROI_if_resolved": existing_record.get("ROI_if_resolved"),
                    "primary_root_cause": existing_record.get("primary_root_cause"),
                    "secondary_root_cause": existing_record.get("secondary_root_cause"),
                }
            }
            
            current_stage = "Priced"
            if not has_valid_advocate_state(existing_record):
                current_stage = "Advocate Pending"
            elif not has_valid_auditor_state(existing_record):
                current_stage = "Audit Pending"
            else:
                current_stage = "Completed"

            return {
                "economist_payload": reused_payload,
                "current_status": AgentStatus.SUCCESS,
                "current_stage": current_stage,
                "decision_record": existing_record,
            }
        else:
            logger.info(f"[Economist Node] [EXECUTE] Executing Economist.")

    try:
        response: Dict[str, Any] = run_economist_agent(decision_input)
        resp_status_str = str(response.get("status", AgentStatus.SUCCESS.value))
        confidence_val = _safe_int(response.get("confidence"), 95)
        reasoning_text = str(response.get("reasoning", "Economist completed financial delay modeling."))

        try:
            status_enum = AgentStatus(resp_status_str)
        except ValueError:
            status_enum = AgentStatus.SUCCESS if resp_status_str == "SUCCESS" else AgentStatus.FAILED

        if status_enum == AgentStatus.FAILED:
            error_msg = f"Economist Agent pricing failure: {reasoning_text}"
            logger.error(f"[Economist Node] {error_msg}")
            audit_entry: Dict[str, Any] = {
                "step": "economist",
                "agent": "Economist",
                "status": AgentStatus.FAILED.value,
                "timestamp": now_utc,
                "summary": error_msg,
                "confidence": confidence_val,
            }
            return {
                "economist_payload": response,
                "current_status": AgentStatus.FAILED,
                "current_stage": "Failed",
                "audit_trail": [audit_entry],
                "errors": [error_msg],
            }

        # Check confidence threshold
        if confidence_val < 50:
            status_enum = AgentStatus.LOW_CONFIDENCE

        stage_name = "Priced" if status_enum == AgentStatus.SUCCESS else "Low Confidence Pricing"
        audit_entry = {
            "step": "economist",
            "agent": "Economist",
            "status": status_enum.value,
            "timestamp": now_utc,
            "summary": reasoning_text,
            "confidence": confidence_val,
        }

        updated_state = dict(state)
        updated_state["economist_payload"] = response
        updated_record = synthesize_decision_record(
            cast(DecideOrchestratorState, updated_state),
            stage=stage_name,
            status=status_enum,
        )

        logger.info(
            f"[Economist Node] Pricing Complete: Risk Score={updated_record.get('risk_score')}, "
            f"Projected 7-Day Loss=${updated_record.get('projected_loss_7_days'):,.2f}"
        )

        return {
            "economist_payload": response,
            "current_status": status_enum,
            "current_stage": stage_name,
            "decision_record": updated_record,
            "audit_trail": [audit_entry],
        }

    except Exception as exc:
        err_msg = f"Unhandled Exception in economist_node: {type(exc).__name__} - {str(exc)}"
        logger.critical(f"[Economist Node] {err_msg}\n{traceback.format_exc()}")
        audit_entry = {
            "step": "economist",
            "agent": "Economist",
            "status": AgentStatus.FAILED.value,
            "timestamp": now_utc,
            "summary": err_msg,
            "confidence": 0,
        }
        return {
            "current_status": AgentStatus.FAILED,
            "current_stage": "Failed",
            "audit_trail": [audit_entry],
            "errors": [err_msg],
        }


# ---------------------------------------------------------------------------
# Node 3: Advocate Agent Node
# ---------------------------------------------------------------------------
def advocate_node(state: DecideOrchestratorState) -> Dict[str, Any]:
    """
    Executes the Advocate Agent node to formulate actionable bottleneck interventions.

    Responsibilities:
      - Integrates Scout identity context and Economist risk modeling.
      - Formulates exactly 3 prioritized recommendations with net savings calculations.
      - Maps risk scores to standardized UrgencyLevel.
      - Immutably updates `advocate_payload`, `current_status`, and `current_stage`.
      - Appends a structured audit event to `audit_trail`.
      - Captures failures into `errors` and transitions status to `FAILED`.

    Args:
        state: Current graph state.

    Returns:
        Dictionary of state updates.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    scout_out: Dict[str, Any] = {}
    if state.get("scout_payload") and isinstance(state["scout_payload"], dict):
        scout_out = state["scout_payload"].get("output") or {}

    economist_out: Dict[str, Any] = {}
    if state.get("economist_payload") and isinstance(state["economist_payload"], dict):
        economist_out = state["economist_payload"].get("output") or {}

    decision_id: str = state.get("decision_id") or "DEC-UNKNOWN"
    meta: Dict[str, Any] = state.get("metadata") or {}
    elapsed_hours: float = _safe_float(meta.get("elapsed_hours"), 0.0)

    logger.info(f"[Advocate Node] Formulating actionable interventions for Decision ID: {decision_id}")

    # Prepare merged input payload for Advocate
    advocate_input: Dict[str, Any] = {
        "decision_id": decision_id,
        "title": scout_out.get("title", "Untitled Decision"),
        "department": scout_out.get("department", "Operations"),
        "decision_type": scout_out.get("decision_type", "Other"),
        "business_unit": scout_out.get("business_unit", "Corporate"),
        "priority": scout_out.get("priority", "Medium"),
        "sla_total_hours": _safe_int(scout_out.get("sla_total_hours"), 72),
        "elapsed_hours": elapsed_hours,
        "raw_content": str(state.get("raw_input", "")),
        "dependencies": scout_out.get("dependencies", []),
        "current_owner": scout_out.get("current_owner"),
        "next_escalation": scout_out.get("next_escalation"),
        # Financial metrics from Economist
        "risk_score": _safe_float(economist_out.get("risk_score"), 5.0),
        "risk_level": economist_out.get("risk_level", "Medium"),
        "breach_probability": _safe_float(economist_out.get("breach_probability"), 0.5),
        "cost_per_day": _safe_float(economist_out.get("cost_per_day"), 0.0),
        "estimated_loss": _safe_float(economist_out.get("estimated_loss"), 0.0),
        "projected_loss_3_days": _safe_float(economist_out.get("projected_loss_3_days"), 0.0),
        "projected_loss_7_days": _safe_float(economist_out.get("projected_loss_7_days"), 0.0),
        "ROI_if_resolved": _safe_float(economist_out.get("ROI_if_resolved"), 0.0),
        "primary_root_cause": economist_out.get("primary_root_cause", "Process - Indecision"),
        "secondary_root_cause": economist_out.get("secondary_root_cause", "None"),
        "financial_breakdown": economist_out.get("financial_breakdown", {}),
    }

    if state.get("decision_record"):
        existing_record = state.get("decision_record", {})
        if has_valid_advocate_state(existing_record):
            logger.info(f"[Advocate Node] [REUSE] Bypassing execution. Using existing valid state.")
            reused_payload = {
                "status": "SUCCESS",
                "data": {
                    "stakeholders": existing_record.get("stakeholders"),
                    "top_3_recommendations": existing_record.get("top_3_recommendations"),
                    "recommended_action": existing_record.get("recommended_action"),
                    "action_reason": existing_record.get("action_reason"),
                }
            }
            
            current_stage = "Recommended"
            if not has_valid_auditor_state(existing_record):
                current_stage = "Audit Pending"
            else:
                current_stage = "Completed"

            return {
                "advocate_payload": reused_payload,
                "current_status": AgentStatus.SUCCESS,
                "current_stage": current_stage,
                "decision_record": existing_record,
            }
        else:
            logger.info(f"[Advocate Node] [EXECUTE] Executing Advocate.")

    try:
        response: Dict[str, Any] = run_advocate_agent(advocate_input, metadata=meta)
        resp_status_str = str(response.get("status", AgentStatus.SUCCESS.value))
        confidence_val = _safe_int(response.get("confidence"), 90)
        reasoning_text = str(response.get("reasoning", "Advocate formulated actionable resolution plan."))

        try:
            status_enum = AgentStatus(resp_status_str)
        except ValueError:
            status_enum = AgentStatus.SUCCESS if resp_status_str == "SUCCESS" else AgentStatus.FAILED

        if status_enum == AgentStatus.FAILED:
            error_msg = f"Advocate Agent recommendation failure: {reasoning_text}"
            logger.error(f"[Advocate Node] {error_msg}")
            audit_entry: Dict[str, Any] = {
                "step": "advocate",
                "agent": "Advocate",
                "status": AgentStatus.FAILED.value,
                "timestamp": now_utc,
                "summary": error_msg,
                "confidence": confidence_val,
            }
            return {
                "advocate_payload": response,
                "current_status": AgentStatus.FAILED,
                "current_stage": "Failed",
                "audit_trail": [audit_entry],
                "errors": [error_msg],
            }

        if confidence_val < 50:
            status_enum = AgentStatus.LOW_CONFIDENCE

        stage_name = "Recommended" if status_enum == AgentStatus.SUCCESS else "Low Confidence Recommendations"
        audit_entry = {
            "step": "advocate",
            "agent": "Advocate",
            "status": status_enum.value,
            "timestamp": now_utc,
            "summary": reasoning_text,
            "confidence": confidence_val,
        }

        updated_state = dict(state)
        updated_state["advocate_payload"] = response
        updated_record = synthesize_decision_record(
            cast(DecideOrchestratorState, updated_state),
            stage=stage_name,
            status=status_enum,
        )

        logger.info(
            f"[Advocate Node] Recommendations ready: Top Action='{updated_record.get('recommended_action')}'"
        )

        return {
            "advocate_payload": response,
            "current_status": status_enum,
            "current_stage": stage_name,
            "decision_record": updated_record,
            "audit_trail": [audit_entry],
        }

    except Exception as exc:
        err_msg = f"Unhandled Exception in advocate_node: {type(exc).__name__} - {str(exc)}"
        logger.critical(f"[Advocate Node] {err_msg}\n{traceback.format_exc()}")
        audit_entry = {
            "step": "advocate",
            "agent": "Advocate",
            "status": AgentStatus.FAILED.value,
            "timestamp": now_utc,
            "summary": err_msg,
            "confidence": 0,
        }
        return {
            "current_status": AgentStatus.FAILED,
            "current_stage": "Failed",
            "audit_trail": [audit_entry],
            "errors": [err_msg],
        }


# ---------------------------------------------------------------------------
# Node 4: Auditor Agent Node
# ---------------------------------------------------------------------------
def auditor_node(state: DecideOrchestratorState) -> Dict[str, Any]:
    """
    Executes the Auditor Agent node as the pre-execution governance gate.

    Responsibilities:
      - Evaluates fairness, single-decision bias, and compliance policy violations.
      - Renders an authoritative AuditVerdict (APPROVED, NEEDS_REVISION, REJECTED, ESCALATED_TO_HUMAN).
      - Routes decisions needing human review by setting status to `WAITING_FOR_APPROVAL`.
      - Synthesizes the finalized consolidated Decision Record.
      - Appends a structured audit event to `audit_trail`.
      - Captures failures into `errors` and transitions status to `FAILED`.

    Args:
        state: Current graph state.

    Returns:
        Dictionary of state updates.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    scout_out: Dict[str, Any] = {}
    if state.get("scout_payload") and isinstance(state["scout_payload"], dict):
        scout_out = state["scout_payload"].get("output") or {}

    economist_out: Dict[str, Any] = {}
    if state.get("economist_payload") and isinstance(state["economist_payload"], dict):
        economist_out = state["economist_payload"].get("output") or {}

    advocate_data: Dict[str, Any] = {}
    if state.get("advocate_payload") and isinstance(state["advocate_payload"], dict):
        advocate_data = state["advocate_payload"].get("data") or {}

    decision_id: str = state.get("decision_id") or "DEC-UNKNOWN"
    meta: Dict[str, Any] = state.get("metadata") or {}
    elapsed_hours: float = _safe_float(meta.get("elapsed_hours"), 0.0)

    logger.info(f"[Auditor Node] Executing governance audit gate for Decision ID: {decision_id}")

    # Prepare composite input payload for Auditor
    auditor_input: Dict[str, Any] = {
        "decision_id": decision_id,
        "title": scout_out.get("title", "Untitled Decision"),
        "department": scout_out.get("department", "Operations"),
        "decision_type": scout_out.get("decision_type", "Other"),
        "business_unit": scout_out.get("business_unit", "Corporate"),
        "priority": scout_out.get("priority", "Medium"),
        "sla_total_hours": _safe_int(scout_out.get("sla_total_hours"), 72),
        "elapsed_hours": elapsed_hours,
        "raw_content": str(state.get("raw_input", "")),
        "dependencies": scout_out.get("dependencies", []),
        "current_owner": scout_out.get("current_owner"),
        "next_escalation": scout_out.get("next_escalation"),
        # Economist
        "risk_score": _safe_float(economist_out.get("risk_score"), 5.0),
        "projected_loss_7_days": _safe_float(economist_out.get("projected_loss_7_days"), 0.0),
        "estimated_loss": _safe_float(economist_out.get("estimated_loss"), 0.0),
        "primary_root_cause": economist_out.get("primary_root_cause", "Process - Indecision"),
        # Advocate
        "recommended_action": advocate_data.get("recommended_action", ""),
        "top_3_recommendations": advocate_data.get("top_3_recommendations", []),
    }

    if state.get("decision_record"):
        existing_record = state.get("decision_record", {})
        if has_valid_auditor_state(existing_record):
            logger.info(f"[Auditor Node] [REUSE] Bypassing execution. Using existing valid state.")
            
            reused_payload = {
                "status": "SUCCESS",
                "data": {
                    "fairness_flag": existing_record.get("fairness_flag"),
                    "audit_rationale": existing_record.get("audit_notes"),
                }
            }

            # Map existing stage to AgentStatus if possible, else default
            next_status = AgentStatus.APPROVED
            stage_name = existing_record.get("current_stage", "Audited")
            if "Pending" in stage_name or "Waiting" in stage_name:
                next_status = AgentStatus.WAITING_FOR_APPROVAL
            elif "Reject" in stage_name:
                next_status = AgentStatus.REJECTED
                
            return {
                "auditor_payload": reused_payload,
                "current_status": next_status,
                "current_stage": stage_name,
                "decision_record": existing_record,
            }
        else:
            logger.info(f"[Auditor Node] [EXECUTE] Executing Auditor.")

    try:
        response: Dict[str, Any] = run_auditor_agent(auditor_input)
        resp_status_str = str(response.get("status", AgentStatus.SUCCESS.value))
        confidence_val = _safe_int(response.get("confidence"), 95)
        reasoning_text = str(response.get("reasoning", "Auditor evaluated governance and compliance."))
        data: Dict[str, Any] = response.get("data") or {}

        raw_verdict = str(data.get("final_verdict", AuditVerdict.APPROVED.value))

        # Evaluate verdict and determine workflow transition status
        if resp_status_str == AgentStatus.FAILED.value:
            next_status = AgentStatus.FAILED
            stage_name = "Failed"
        elif raw_verdict in [AuditVerdict.ESCALATED_TO_HUMAN.value, AuditVerdict.NEEDS_REVISION.value]:
            next_status = AgentStatus.WAITING_FOR_APPROVAL
            stage_name = "Pending Governance Review"
        elif raw_verdict == AuditVerdict.REJECTED.value:
            next_status = AgentStatus.REJECTED
            stage_name = "Rejected"
        elif resp_status_str == AgentStatus.LOW_CONFIDENCE.value:
            next_status = AgentStatus.LOW_CONFIDENCE
            stage_name = "Low Confidence Audit"
        else:
            next_status = AgentStatus.APPROVED
            stage_name = "Audited"

        audit_entry: Dict[str, Any] = {
            "step": "auditor",
            "agent": "Auditor",
            "status": next_status.value,
            "timestamp": now_utc,
            "summary": f"Audit Verdict: {raw_verdict}. {reasoning_text}",
            "confidence": confidence_val,
        }

        updated_state = dict(state)
        updated_state["auditor_payload"] = response
        final_record = synthesize_decision_record(
            cast(DecideOrchestratorState, updated_state),
            stage=stage_name,
            status=next_status,
        )

        logger.info(
            f"[Auditor Node] Governance Concluded: Verdict={raw_verdict}, "
            f"Next Status={next_status.value}, Stage={stage_name}"
        )

        return {
            "auditor_payload": response,
            "current_status": next_status,
            "current_stage": stage_name,
            "decision_record": final_record,
            "audit_trail": [audit_entry],
        }

    except Exception as exc:
        err_msg = f"Unhandled Exception in auditor_node: {type(exc).__name__} - {str(exc)}"
        logger.critical(f"[Auditor Node] {err_msg}\n{traceback.format_exc()}")
        audit_entry = {
            "step": "auditor",
            "agent": "Auditor",
            "status": AgentStatus.FAILED.value,
            "timestamp": now_utc,
            "summary": err_msg,
            "confidence": 0,
        }
        return {
            "current_status": AgentStatus.FAILED,
            "current_stage": "Failed",
            "audit_trail": [audit_entry],
            "errors": [err_msg],
        }


# ---------------------------------------------------------------------------
# Node 5: Human-in-the-Loop Node
# ---------------------------------------------------------------------------
def human_in_the_loop_node(state: DecideOrchestratorState) -> Dict[str, Any]:
    """
    Executes the Human-in-the-Loop (HITL) gate for approvals, overrides, and resolutions.

    Responsibilities:
      - Inspects `state['human_feedback']` for operator action, approval, or override.
      - Compares `action_taken` against `recommended_action`; detects human override.
      - When human input is present, updates resolution fields and sets stage to `Completed` / `Resolved`.
      - When human input is absent, pauses the workflow in `WAITING_FOR_APPROVAL` state.
      - Immutably records audit entries to `audit_trail`.

    Args:
        state: Current graph state.

    Returns:
        Dictionary of state updates.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    feedback: Optional[Dict[str, Any]] = state.get("human_feedback")
    existing_record: Dict[str, Any] = state.get("decision_record") or {}
    advocate_data: Dict[str, Any] = {}
    if state.get("advocate_payload") and isinstance(state["advocate_payload"], dict):
        advocate_data = state["advocate_payload"].get("data") or {}

    recommended_action = str(
        advocate_data.get("recommended_action") or existing_record.get("recommended_action") or ""
    )

    logger.info(f"[HITL Node] Evaluating human feedback for Decision ID: {state.get('decision_id')}")

    if feedback is not None and isinstance(feedback, dict):
        # Human operator took action
        action_taken: str = str(feedback.get("action_taken") or recommended_action or "Approved")
        approved: bool = bool(feedback.get("approved", True))
        is_override: bool = (action_taken.strip().lower() != recommended_action.strip().lower())
        override_reason: Optional[str] = (
            str(feedback.get("override_reason")) if is_override else None
        )

        resolution_hours: float = _safe_float(
            feedback.get("resolution_time_hours") or existing_record.get("elapsed_hours"), 0.0
        )
        actual_loss: float = _safe_float(feedback.get("actual_loss"), 0.0)
        projected_7_days: float = _safe_float(existing_record.get("projected_loss_7_days"), 0.0)
        loss_saved: float = _safe_float(
            feedback.get("loss_saved") or max(0.0, projected_7_days - actual_loss), 0.0
        )

        final_status = AgentStatus.APPROVED if approved else AgentStatus.REJECTED
        final_stage = "Completed" if approved else "Rejected"

        summary_msg = (
            f"Human Operator recorded action '{action_taken}' "
            f"[Approved: {approved}, Override: {is_override}, Saved: ${loss_saved:,.2f}]."
        )

        audit_entry: Dict[str, Any] = {
            "step": "human_in_the_loop",
            "agent": "HumanReviewer",
            "status": final_status.value,
            "timestamp": now_utc,
            "summary": summary_msg,
            "confidence": 100,
        }

        # Update Decision Record with final resolution
        updated_record = dict(existing_record)
        updated_record.update(
            {
                "current_stage": final_stage,
                "current_owner": None,  # Per API Contract §4.1: cleared on resolution
                "next_escalation": None,
                "action_taken": action_taken,
                "resolved": True,
                "resolution_time_hours": resolution_hours,
                "actual_loss": actual_loss,
                "loss_saved": loss_saved,
                "human_override": is_override,
                "override_reason": override_reason,
                "last_updated": now_utc,
            }
        )

        logger.info(f"[HITL Node] Resolution recorded: Status={final_status.value}, Stage={final_stage}")

        return {
            "current_status": final_status,
            "current_stage": final_stage,
            "decision_record": updated_record,
            "human_feedback": None,  # Add this line here
            "audit_trail": [audit_entry],
        }

    # No feedback yet provided - graph pauses awaiting human operator
    logger.info("[HITL Node] No human feedback provided; pausing state in WAITING_FOR_APPROVAL.")
    audit_entry = {
        "step": "human_in_the_loop",
        "agent": "Orchestrator",
        "status": AgentStatus.WAITING_FOR_APPROVAL.value,
        "timestamp": now_utc,
        "summary": "Execution paused at Human-in-the-Loop gate awaiting executive review/approval.",
        "confidence": 100,
    }

    updated_record = dict(existing_record)
    updated_record["current_stage"] = "Pending Human Review"
    updated_record["last_updated"] = now_utc

    return {
        "current_status": AgentStatus.WAITING_FOR_APPROVAL,
        "current_stage": "Pending Human Review",
        "decision_record": updated_record,
        "audit_trail": [audit_entry],
    }


# ---------------------------------------------------------------------------
# Node 6: Fallback / Error Handling Node
# ---------------------------------------------------------------------------
def fallback_error_node(state: DecideOrchestratorState) -> Dict[str, Any]:
    """
    Handles workflow fallback routing, error containment, and triage logging.

    Responsibilities:
      - Consolidates error messages and low-confidence anomalies.
      - Sets the final stage to `Failed` or `Needs Triage`.
      - Appends a definitive error summary to `audit_trail`.

    Args:
        state: Current graph state.

    Returns:
        Dictionary of state updates.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    status = state.get("current_status", AgentStatus.FAILED)
    errors = state.get("errors", [])
    existing_record: Dict[str, Any] = state.get("decision_record") or {}

    stage_name = "Failed" if status == AgentStatus.FAILED else "Needs Triage"
    error_summary = (
        f"Workflow terminated in {stage_name} state. Total logged errors: {len(errors)}. "
        f"Latest: {errors[-1] if errors else 'No specific error trace.'}"
    )

    logger.warning(f"[Fallback Node] {error_summary}")

    audit_entry: Dict[str, Any] = {
        "step": "fallback_error",
        "agent": "Orchestrator",
        "status": status.value if hasattr(status, "value") else str(status),
        "timestamp": now_utc,
        "summary": error_summary,
        "confidence": 0,
    }

    updated_record = dict(existing_record)
    updated_record["current_stage"] = stage_name
    updated_record["last_updated"] = now_utc

    return {
        "current_stage": stage_name,
        "decision_record": updated_record,
        "audit_trail": [audit_entry],
    }


# ---------------------------------------------------------------------------
# Conditional Routers
# ---------------------------------------------------------------------------
def route_after_scout(state: DecideOrchestratorState) -> Literal["economist_node", "human_node", "error_node", "__end__"]:
    """
    Evaluates Scout execution results and routes to next graph node.

    Routing rules:
      - FAILED -> error_node
      - LOW_CONFIDENCE -> error_node
      - NEED_MORE_INFORMATION -> human_node
      - WAITING_FOR_APPROVAL -> human_node
      - SUCCESS -> economist_node
    """
    status = state.get("current_status", AgentStatus.SUCCESS)

    if status == AgentStatus.FAILED:
        return "error_node"
    if status == AgentStatus.LOW_CONFIDENCE:
        return "error_node"
    if status in [AgentStatus.NEED_MORE_INFORMATION, AgentStatus.WAITING_FOR_APPROVAL]:
        return "human_node"

    return "economist_node"


def route_after_economist(state: DecideOrchestratorState) -> Literal["advocate_node", "human_node", "error_node", "__end__"]:
    """
    Evaluates Economist pricing results and routes to Advocate or error handling.

    Routing rules:
      - FAILED -> error_node
      - LOW_CONFIDENCE -> error_node
      - WAITING_FOR_APPROVAL -> human_node
      - SUCCESS -> advocate_node
    """
    status = state.get("current_status", AgentStatus.SUCCESS)

    if status == AgentStatus.FAILED:
        return "error_node"
    if status == AgentStatus.LOW_CONFIDENCE:
        return "error_node"
    if status == AgentStatus.WAITING_FOR_APPROVAL:
        return "human_node"

    return "advocate_node"


def route_after_advocate(state: DecideOrchestratorState) -> Literal["auditor_node", "human_node", "error_node", "__end__"]:
    """
    Evaluates Advocate recommendations and routes to Auditor governance gate.

    Routing rules:
      - FAILED -> error_node
      - LOW_CONFIDENCE -> error_node
      - WAITING_FOR_APPROVAL -> human_node
      - SUCCESS -> auditor_node
    """
    status = state.get("current_status", AgentStatus.SUCCESS)

    if status == AgentStatus.FAILED:
        return "error_node"
    if status == AgentStatus.LOW_CONFIDENCE:
        return "error_node"
    if status == AgentStatus.WAITING_FOR_APPROVAL:
        return "human_node"

    return "auditor_node"


def route_after_auditor(state: DecideOrchestratorState) -> Literal["human_node", "error_node", "__end__"]:
    """
    Evaluates Auditor governance verdict and routes to HITL, error handler, or END.

    Routing rules:
      - WAITING_FOR_APPROVAL -> human_node
      - FAILED -> error_node
      - LOW_CONFIDENCE -> error_node
      - APPROVED / REJECTED / SUCCESS -> END
    """
    status = state.get("current_status", AgentStatus.SUCCESS)

    if status == AgentStatus.WAITING_FOR_APPROVAL:
        return "human_node"
    if status == AgentStatus.FAILED:
        return "error_node"
    if status == AgentStatus.LOW_CONFIDENCE:
        return "error_node"

    return "__end__"


# ---------------------------------------------------------------------------
# Graph Construction & Compilation
# ---------------------------------------------------------------------------
def create_decide_graph() -> StateGraph[DecideOrchestratorState]:
    """
    Constructs and links the DECIDE multi-agent orchestration StateGraph.

    Returns:
        Configured StateGraph instance before compilation.
    """
    workflow: StateGraph[DecideOrchestratorState] = StateGraph(DecideOrchestratorState)

    # 1. Register Node Callables
    workflow.add_node("scout_node", scout_node)
    workflow.add_node("economist_node", economist_node)
    workflow.add_node("advocate_node", advocate_node)
    workflow.add_node("auditor_node", auditor_node)
    workflow.add_node("human_node", human_in_the_loop_node)
    workflow.add_node("error_node", fallback_error_node)

    # 2. Add Ingestion Edge: START -> Scout
    workflow.add_edge(START, "scout_node")

    # 3. Add Conditional Control Flow Edges
    workflow.add_conditional_edges(
        "scout_node",
        route_after_scout,
        {
            "economist_node": "economist_node",
            "human_node": "human_node",
            "error_node": "error_node",
            "__end__": END,
        },
    )

    workflow.add_conditional_edges(
        "economist_node",
        route_after_economist,
        {
            "advocate_node": "advocate_node",
            "human_node": "human_node",
            "error_node": "error_node",
            "__end__": END,
        },
    )

    workflow.add_conditional_edges(
        "advocate_node",
        route_after_advocate,
        {
            "auditor_node": "auditor_node",
            "human_node": "human_node",
            "error_node": "error_node",
            "__end__": END,
        },
    )

    workflow.add_conditional_edges(
        "auditor_node",
        route_after_auditor,
        {
            "human_node": "human_node",
            "error_node": "error_node",
            "__end__": END,
        },
    )

    # 4. Terminal Edges
    workflow.add_edge("human_node", END)
    workflow.add_edge("error_node", END)

    return workflow


# ---------------------------------------------------------------------------
# Module-Level Compiled Application
# ---------------------------------------------------------------------------
# Instantiate the graph workflow and compile into the executable application
workflow = create_decide_graph()
app = workflow.compile()

__all__ = [
    "app",
    "workflow",
    "create_decide_graph",
    "scout_node",
    "economist_node",
    "advocate_node",
    "auditor_node",
    "human_in_the_loop_node",
    "fallback_error_node",
    "route_after_scout",
    "route_after_economist",
    "route_after_advocate",
    "route_after_auditor",
    "synthesize_decision_record",
    "DecideOrchestratorState",
    "AgentStatus",
]
