"""
DECIDE Multi-Agent Governance System - Scout Agent Execution Engine
===================================================================
Production-ready Scout Agent implementation with strict separation of concerns,
Pydantic output parsing, explainability scoring, robust error resilience, 
and PII sanitization.
"""

import os
import json
import uuid
import traceback
from datetime import datetime, timezone
from typing import Union, Dict, Any, Optional, List

from app.core.llm import llm_manager

from decide_scout_agent.models import (
    AgentStatus,
    PriorityLevel,
    RawIngestionRecord,
    SourceMetadata,
    SourceSystemType,
    ScoutDecisionOutput,
    ScoutLLMExtractionResult,
    ScoutAgentResponse,
)
from decide_scout_agent.prompts import SCOUT_SYSTEM_PROMPT, SCOUT_USER_PROMPT_TEMPLATE
from decide_scout_agent.security import setup_scout_logger, mask_pii

logger = setup_scout_logger("DECIDE.ScoutAgent")


class ScoutAgent:
    """
    The Scout Agent is responsible for ingesting raw unstructured context from
    connected enterprise tools (Email, ERP, CRM, Ticketing) and detecting pending
    business decisions.
    
    Governance Constraints:
    - Strictly single-responsibility: Ingestion & Detection only.
    - No calculation of financial loss, ROI, or risk scores (Economist's job).
    - No generation of action recommendations or drafting messages (Advocate's job).
    - No bias checking or audit reviews (Auditor's job).
    - Returns output exclusively to the Orchestrator.
    - Read-only data access.
    """

    def __init__(self):
        logger.info("Initialized ScoutAgent [Provider: shared LLMManager]")

    def _generate_decision_id(self, existing_id: Optional[str] = None) -> str:
        """Generates or validates standard DECIDE Decision ID (e.g., 'DEC-1045')."""
        if existing_id and existing_id.strip():
            cleaned = existing_id.strip()
            if cleaned.startswith("DEC-"):
                return cleaned
            return f"DEC-{cleaned}"
        short_id = uuid.uuid4().hex[:4].upper()
        return f"DEC-{short_id}"

    def _call_llm(self, prompt: str) -> ScoutLLMExtractionResult:
        """
        Executes structured LLM extraction using shared LLMManager.
        """
        return llm_manager.generate(
            agent_name="Scout",
            system_prompt=SCOUT_SYSTEM_PROMPT,
            user_prompt=prompt,
            response_model=ScoutLLMExtractionResult
        )

    def process_record(
        self, 
        record: RawIngestionRecord
    ) -> ScoutAgentResponse:
        """
        Executes the detection pipeline for a single raw ingestion record.
        Enforces complete error handling, explainability, and graceful failure.
        """
        decision_id = self._generate_decision_id(record.decision_id)
        current_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        logger.info(f"Processing ingestion record [Decision ID: {decision_id}, Source: {record.metadata.system_type}]")

        try:
            extraction_result = None

            # Attempt deterministic extraction if it's JSON structured data
            is_structured = False
            data = None
            try:
                data = json.loads(record.raw_content)
                if isinstance(data, dict):
                    title = str(data.get("title", "")).strip()
                    if title and title != "Pending Decision Extraction":
                        is_structured = True
            except (json.JSONDecodeError, TypeError):
                pass

            if is_structured and data is not None:
                logger.info(f"Using deterministic extraction for {decision_id} from structured input.")
                
                # Safe mapping helper
                def get_enum(enum_cls, val, default):
                    try:
                        return enum_cls(val) if val else default
                    except ValueError:
                        return default
                        
                from decide_scout_agent.models import DepartmentEnum, DecisionTypeEnum

                try:
                    extracted = ScoutDecisionOutput(
                        title=str(data.get("title")),
                        department=get_enum(DepartmentEnum, data.get("department"), DepartmentEnum.OTHER),
                        decision_type=get_enum(DecisionTypeEnum, data.get("decision_type"), DecisionTypeEnum.OTHER),
                        business_unit=str(data.get("business_unit") or "Corporate"),
                        priority=get_enum(PriorityLevel, data.get("priority"), PriorityLevel.MEDIUM),
                        sla_total_hours=float(data.get("sla_total_hours") or 72.0),
                        current_owner=str(data.get("current_owner") or ""),
                        next_escalation=str(data.get("next_escalation") or ""),
                        dependencies=data.get("dependencies") or []
                    )
                    
                    extraction_result = ScoutLLMExtractionResult(
                        has_unresolved_decision=not bool(data.get("resolved", False)),
                        confidence=100,
                        reasoning="Deterministically extracted from structured state.",
                        needs_more_information=False,
                        missing_information_details=[],
                        extracted_data=extracted
                    )
                except Exception as eval_err:
                    # Do not swallow programming errors during structured extraction
                    raise ValueError(f"Failed to map structured input: {eval_err}") from eval_err

            if not extraction_result:
                # Fallback to LLM only if it's genuinely unstructured
                # Build structured prompt with sanitized dynamic string inputs
                raw_content = record.raw_content.replace("{", "{{").replace("}", "}}")
                external_reference = (record.metadata.external_reference_id or "N/A").replace("{", "{{").replace("}", "}}")
                system_type = str(record.metadata.system_type.value).replace("{", "{{").replace("}", "}}")
                timestamp = (
                    record.metadata.timestamp.isoformat() if record.metadata.timestamp else current_time
                ).replace("{", "{{").replace("}", "}}")
    
                prompt = SCOUT_USER_PROMPT_TEMPLATE.format(
                    system_type=system_type,
                    external_reference=external_reference,
                    timestamp=timestamp,
                    raw_content=raw_content
                )
    
                # Call extraction model
                try:
                    extraction_result = self._call_llm(prompt)
                except Exception as llm_exc:
                    logger.warning(f"Scout LLM extraction failed: {llm_exc}. Using deterministic fallback.")
                    from decide_scout_agent.models import DepartmentEnum, DecisionTypeEnum
                    extracted = ScoutDecisionOutput(
                        title="Decision Detected (Fallback)",
                        department=DepartmentEnum.OTHER,
                        decision_type=DecisionTypeEnum.OTHER,
                        business_unit="Corporate",
                        priority=PriorityLevel.MEDIUM,
                        sla_total_hours=72.0,
                        current_owner="Unassigned",
                        next_escalation="",
                        dependencies=[]
                    )
                    extraction_result = ScoutLLMExtractionResult(
                        has_unresolved_decision=True,
                        confidence=50,
                        reasoning="Deterministic fallback due to LLM timeout/failure.",
                        needs_more_information=False,
                        missing_information_details=[],
                        extracted_data=extracted
                    )

            # Evaluate extraction status and missing information
            if not extraction_result.has_unresolved_decision:
                logger.info(f"No unresolved decision found for {decision_id}. Marking as SKIPPED.")
                return ScoutAgentResponse(
                    decision_id=decision_id,
                    agent="Scout",
                    status=AgentStatus.SKIPPED,
                    confidence=extraction_result.confidence,
                    timestamp=current_time,
                    reasoning=mask_pii(extraction_result.reasoning),
                    output=None
                )

            if extraction_result.needs_more_information:
                missing_str = "; ".join(extraction_result.missing_information_details) if extraction_result.missing_information_details else "Uncertain context"
                logger.warning(f"Incomplete decision data for {decision_id}. Missing: {missing_str}")
                return ScoutAgentResponse(
                    decision_id=decision_id,
                    agent="Scout",
                    status=AgentStatus.NEED_MORE_INFORMATION,
                    confidence=extraction_result.confidence,
                    timestamp=current_time,
                    reasoning=mask_pii(f"Decision detected but required context is missing: {missing_str}. Details: {extraction_result.reasoning}"),
                    output=None
                )

            if extraction_result.confidence < 40:
                logger.warning(f"Low confidence ({extraction_result.confidence}%) for {decision_id}.")
                return ScoutAgentResponse(
                    decision_id=decision_id,
                    agent="Scout",
                    status=AgentStatus.LOW_CONFIDENCE,
                    confidence=extraction_result.confidence,
                    timestamp=current_time,
                    reasoning=mask_pii(f"Confidence score {extraction_result.confidence}% is below threshold. {extraction_result.reasoning}"),
                    output=None
                )

            # Successful extraction
            logger.info(f"Decision {decision_id} successfully detected: '{extraction_result.extracted_data.title}'")
            return ScoutAgentResponse(
                decision_id=decision_id,
                agent="Scout",
                status=AgentStatus.SUCCESS,
                confidence=extraction_result.confidence,
                timestamp=current_time,
                reasoning=mask_pii(extraction_result.reasoning),
                output=extraction_result.extracted_data
            )

        except Exception as e:
            # Fail gracefully: Catch exception, set FAILED status, put error in reasoning, return to Orchestrator
            error_trace = traceback.format_exc()
            logger.error(f"ScoutAgent encountered unhandled exception for {decision_id}: {error_trace}")
            
            return ScoutAgentResponse(
                decision_id=decision_id,
                agent="Scout",
                status=AgentStatus.FAILED,
                confidence=0,
                timestamp=current_time,
                reasoning=f"Scout execution error: {type(e).__name__} - {str(e)}",
                output=None
            )


def run_scout_agent(
    input_data: Union[str, RawIngestionRecord, Dict[str, Any]],
    decision_id: Optional[str] = None,
    agent_instance: Optional[ScoutAgent] = None
) -> Dict[str, Any]:
    """
    Standard top-level entrypoint invoked by the DECIDE Orchestrator.
    
    Accepts raw string, dict, or RawIngestionRecord.
    Returns a standardized JSON-serializable dictionary matching Section 3 schema.
    """
    agent = agent_instance or ScoutAgent()
    
    # Normalize input into RawIngestionRecord
    try:
        if isinstance(input_data, str):
            record = RawIngestionRecord(
                decision_id=decision_id,
                raw_content=input_data,
                metadata=SourceMetadata(system_type=SourceSystemType.EMAIL)
            )
        elif isinstance(input_data, dict):
            if "raw_content" in input_data:
                record = RawIngestionRecord.model_validate(input_data)
            else:
                raw_sys_type = input_data.get("system_type") or input_data.get("source")
                sys_type = SourceSystemType.TICKETING
                if raw_sys_type:
                    if isinstance(raw_sys_type, SourceSystemType):
                        sys_type = raw_sys_type
                    elif isinstance(raw_sys_type, str):
                        try:
                            sys_type = SourceSystemType(raw_sys_type.strip().lower())
                        except ValueError:
                            sys_type = SourceSystemType.TICKETING

                record = RawIngestionRecord(
                    decision_id=decision_id or input_data.get("decision_id"),
                    raw_content=json.dumps(input_data),
                    metadata=SourceMetadata(system_type=sys_type)
                )
        elif isinstance(input_data, RawIngestionRecord):
            record = input_data
            if decision_id:
                record.decision_id = decision_id
        else:
            raise TypeError(f"Unsupported input type: {type(input_data)}")

        response = agent.process_record(record)
        return response.model_dump(mode="json")

    except Exception as e:
        # Ultimate fallback safety net
        current_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        fallback_id = decision_id or f"DEC-{uuid.uuid4().hex[:4].upper()}"
        return ScoutAgentResponse(
            decision_id=fallback_id,
            agent="Scout",
            status=AgentStatus.FAILED,
            confidence=0,
            timestamp=current_time,
            reasoning=f"Critical Ingestion Pipeline Failure: {str(e)}",
            output=None
        ).model_dump(mode="json")
