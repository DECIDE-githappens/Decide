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

    def __init__(
        self,
        model_name: Optional[str] = None,
        temperature: float = 0.0,
        api_key: Optional[str] = None,
        provider: str = "auto",
    ):
        self.provider = provider.lower()
        self.temperature = temperature
        
        # Load API keys securely from parameters or environment
        self.openai_api_key = api_key if self.provider in ["auto", "openai"] else None
        self.openai_api_key = self.openai_api_key or os.getenv("OPENAI_API_KEY")
        
        self.gemini_api_key = api_key if self.provider in ["auto", "gemini", "google"] else None
        self.gemini_api_key = self.gemini_api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        
        self.anthropic_api_key = api_key if self.provider in ["auto", "anthropic"] else None
        self.anthropic_api_key = self.anthropic_api_key or os.getenv("ANTHROPIC_API_KEY")

        # Determine actual provider if "auto"
        active_provider = self.provider
        if active_provider == "auto":
            if self.openai_api_key:
                active_provider = "openai"
            elif self.anthropic_api_key:
                active_provider = "anthropic"
            elif self.gemini_api_key:
                active_provider = "gemini"

        # Set default model name per provider if not explicitly provided
        if model_name:
            self.model_name = model_name
        elif active_provider == "anthropic":
            self.model_name = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
        elif active_provider in ["gemini", "google"]:
            self.model_name = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
        else:
            self.model_name = os.getenv("OPENAI_MODEL", "gpt-4o")

        logger.info(f"Initialized ScoutAgent [Model: {self.model_name}, Provider: {self.provider}]")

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
        Executes structured LLM extraction against configured AI providers.
        Dynamically selects the chat model based on self.provider (OpenAI, Anthropic, Gemini).
        Raises an exception if the LLM fails to return a valid structured output.
        """
        errors = []

        # 1. Attempt native OpenAI structured outputs API if provider is openai or auto
        if (self.provider in ["auto", "openai"]) and self.openai_api_key:
            try:
                logger.info(f"[LLM] Provider selected: OpenAI")
                logger.info(f"[LLM] Model: {self.model_name}")
                from openai import OpenAI
                client = OpenAI(api_key=self.openai_api_key)
                response = client.beta.chat.completions.parse(
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": SCOUT_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    response_format=ScoutLLMExtractionResult,
                    temperature=self.temperature,
                )
                parsed = response.choices[0].message.parsed
                if parsed:
                    return parsed
                else:
                    refusal = response.choices[0].message.refusal
                    errors.append(f"OpenAI refused extraction: {refusal}")
            except Exception as e:
                errors.append(f"OpenAI native client error: {str(e)}")

        # 2. Dynamic LangChain Chat Model Selection based on self.provider
        try:
            from langchain_core.messages import SystemMessage, HumanMessage
            llm = None

            # Anthropic Provider
            if (self.provider == "anthropic") or (self.provider == "auto" and self.anthropic_api_key and not self.openai_api_key):
                if not self.anthropic_api_key:
                    raise ValueError("Anthropic API key is required for provider 'anthropic'. Set ANTHROPIC_API_KEY.")
                logger.info(f"[LLM] Provider selected: Anthropic")
                logger.info(f"[LLM] Model: {self.model_name}")
                from langchain_anthropic import ChatAnthropic
                llm = ChatAnthropic(
                    model=self.model_name,
                    temperature=self.temperature,
                    api_key=self.anthropic_api_key
                )

            # Gemini / Google Provider
            elif (self.provider in ["gemini", "google"]) or (self.provider == "auto" and self.gemini_api_key and not self.openai_api_key):
                if not self.gemini_api_key:
                    raise ValueError("Google/Gemini API key is required for provider 'gemini'. Set GEMINI_API_KEY or GOOGLE_API_KEY.")
                logger.info(f"[LLM] Provider selected: Gemini")
                logger.info(f"[LLM] Model: {self.model_name}")
                try:
                    from langchain_google_genai import ChatGoogleGenerativeAI
                except ImportError as e:
                    raise ImportError(
                        "langchain_google_genai package is required for the Gemini provider. Please install langchain-google-genai."
                    ) from e
                llm = ChatGoogleGenerativeAI(
                    model=self.model_name,
                    temperature=self.temperature,
                    google_api_key=self.gemini_api_key
                )

            # OpenAI / Default Provider
            elif (self.provider in ["openai", "langchain", "auto"]) and self.openai_api_key:
                logger.info(f"[LLM] Provider selected: LangChain OpenAI")
                logger.info(f"[LLM] Model: {self.model_name}")
                from langchain_openai import ChatOpenAI
                llm = ChatOpenAI(
                    model=self.model_name,
                    temperature=self.temperature,
                    api_key=self.openai_api_key
                )

            if llm is not None:
                structured_llm = llm.with_structured_output(ScoutLLMExtractionResult)
                result = structured_llm.invoke([
                    SystemMessage(content=SCOUT_SYSTEM_PROMPT),
                    HumanMessage(content=prompt)
                ])
                if isinstance(result, ScoutLLMExtractionResult):
                    return result
                elif isinstance(result, dict):
                    return ScoutLLMExtractionResult.model_validate(result)

        except Exception as e:
            errors.append(f"LangChain ({self.provider}) error: {str(e)}")

        # 3. If no LLM provider succeeded, raise an explicit exception
        err_msg = (
            f"LLM extraction failure for provider '{self.provider}': No configured LLM provider succeeded. "
            f"Details: {'; '.join(errors) if errors else 'No active API key configured.'}"
        )
        logger.error(err_msg)
        raise RuntimeError(err_msg)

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
            # Build structured prompt with sanitized dynamic string inputs to prevent KeyError exceptions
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
            extraction_result: ScoutLLMExtractionResult = self._call_llm(prompt)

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
