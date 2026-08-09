"""
DECIDE Multi-Agent Governance System - Advocate Agent Execution Engine
======================================================================
Production-ready Advocate Agent implementation responsible for formulating prioritized,
concrete, and high-impact recommendations to resolve enterprise decision bottlenecks.
Strictly consumes Economist financial delay models and executes deterministic Python heuristics.
"""

import os
import json
import traceback
from datetime import datetime, timezone
from typing import Union, Dict, Any, Optional, Tuple, List

try:
    from decide_advocate_agent.models import (
        AgentStatus,
        UrgencyLevel,
        ActionType,
        AdvocateRecommendation,
        AdvocateDecisionOutput,
        CandidateRecommendation,
        AdvocateLLMExtractionResult,
        AdvocateAgentResponse,
        AdvocateDecisionInput,
    )
    from decide_advocate_agent.prompts import (
        ADVOCATE_SYSTEM_PROMPT,
        ADVOCATE_USER_PROMPT_TEMPLATE,
    )
    from decide_advocate_agent.security import setup_advocate_logger, mask_pii
except ImportError:
    from models import (
        AgentStatus,
        UrgencyLevel,
        ActionType,
        AdvocateRecommendation,
        AdvocateDecisionOutput,
        CandidateRecommendation,
        AdvocateLLMExtractionResult,
        AdvocateAgentResponse,
        AdvocateDecisionInput,
    )
    from prompts import (
        ADVOCATE_SYSTEM_PROMPT,
        ADVOCATE_USER_PROMPT_TEMPLATE,
    )
    from security import setup_advocate_logger, mask_pii

# Optional imports for upstream type checking
try:
    from decide_economist_agent.models import EconomistDecisionOutput, RootCauseEnum, RiskLevelEnum
except ImportError:
    EconomistDecisionOutput = Any  # type: ignore
    RootCauseEnum = Any  # type: ignore
    RiskLevelEnum = Any  # type: ignore

logger = setup_advocate_logger("DECIDE.AdvocateAgent")


# =============================================================================
# DETERMINISTIC BUSINESS HEURISTICS (Executed strictly in Python)
# =============================================================================
def map_risk_to_urgency(risk_score: float) -> UrgencyLevel:
    """
    Deterministically maps the Economist's mathematical risk score to UrgencyLevel.
    
    Governance Rules:
    - risk_score >= 8.0 -> UrgencyLevel.IMMEDIATE ('Immediate')
    - risk_score >= 5.0 -> UrgencyLevel.HIGH ('High')
    - risk_score >= 2.0 -> UrgencyLevel.MEDIUM ('Medium')
    - Otherwise (< 2.0) -> UrgencyLevel.LOW ('Low')
    """
    score = float(risk_score)
    if score >= 8.0:
        return UrgencyLevel.IMMEDIATE
    elif score >= 5.0:
        return UrgencyLevel.HIGH
    elif score >= 2.0:
        return UrgencyLevel.MEDIUM
    else:
        return UrgencyLevel.LOW


def calculate_net_savings(projected_loss_7_days: float, estimated_cost: float) -> Tuple[float, float]:
    """
    Applies safety clamping on execution cost and computes net savings.
    
    Rules:
    - cost = max(0.0, float(estimated_cost)) to prevent negative hallucinated costs.
    - net_savings = projected_loss_7_days - cost (allowed to be negative if cost > loss).
    """
    clamped_cost = round(max(0.0, float(estimated_cost)), 2)
    net_savings = round(float(projected_loss_7_days) - clamped_cost, 2)
    return clamped_cost, net_savings


def format_top_3_recommendations(
    candidates: List[CandidateRecommendation],
    projected_loss_7_days: float,
    primary_root_cause: str,
    risk_score: float,
) -> List[AdvocateRecommendation]:
    """
    Applies deterministic business rules to format exactly 3 production AdvocateRecommendation items
    with sequential IDs ('REC-01', 'REC-02', 'REC-03'), clamped execution costs, and calculated net savings.
    """
    formatted: List[AdvocateRecommendation] = []

    # Process up to 3 candidate recommendations from LLM
    for i, cand in enumerate(candidates[:3]):
        clamped_cost, net_savings = calculate_net_savings(
            projected_loss_7_days=projected_loss_7_days,
            estimated_cost=cand.estimated_cost_to_execute
        )
        rec_id = f"REC-{i+1:02d}"

        reasoning = cand.reasoning.strip() if cand.reasoning else ""
        if not reasoning:
            reasoning = f"Directly targets '{primary_root_cause}' bottleneck to mitigate risk score {risk_score:.1f}."

        action_clean = cand.action.strip() if cand.action else ""
        if len(action_clean) < 3:
            action_clean = f"Resolve {primary_root_cause} Bottleneck"

        owner_clean = cand.target_owner_role.strip() if cand.target_owner_role else ""
        if len(owner_clean) < 2:
            owner_clean = "Executive Lead"

        formatted.append(
            AdvocateRecommendation(
                recommendation_id=rec_id,
                action=action_clean,
                action_type=cand.action_type,
                confidence_score=round(max(0.0, min(1.0, float(cand.confidence_score))), 2),
                reasoning=reasoning,
                target_owner_role=owner_clean,
                estimated_cost_to_execute=clamped_cost,
                net_savings=net_savings
            )
        )

    # Fallback templates if LLM returned fewer than 3 items
    fallback_templates = [
        (
            "Convene Emergency Stakeholder Decision Caucus",
            ActionType.STAKEHOLDER_ALIGNMENT,
            "Operations Lead",
            0.0,
            f"Expedite cross-functional consensus to resolve {primary_root_cause}."
        ),
        (
            "Establish Escalation Followup & Daily SLA Monitoring",
            ActionType.STANDARD_FOLLOWUP,
            "Decision Coordinator",
            0.0,
            f"Track resolution milestones to prevent further delay decay beyond risk score {risk_score:.1f}."
        ),
        (
            "Escalate to Executive Sponsor for Expedited Sign-Off",
            ActionType.EXECUTIVE_OVERRIDE,
            "Executive Sponsor",
            0.0,
            f"Unblock critical path via executive sponsorship to alleviate {primary_root_cause}."
        )
    ]

    while len(formatted) < 3:
        idx = len(formatted)
        action_title, action_type, owner_role, fallback_cost, fallback_reason = fallback_templates[idx % len(fallback_templates)]
        clamped_cost, net_savings = calculate_net_savings(projected_loss_7_days, fallback_cost)
        formatted.append(
            AdvocateRecommendation(
                recommendation_id=f"REC-{idx+1:02d}",
                action=action_title,
                action_type=action_type,
                confidence_score=0.0,
                reasoning=fallback_reason,
                target_owner_role=owner_role,
                estimated_cost_to_execute=clamped_cost,
                net_savings=net_savings
            )
        )

    return formatted[:3]


# =============================================================================
# ADVOCATE AGENT IMPLEMENTATION
# =============================================================================
class AdvocateAgent:
    """
    The Advocate Agent generates prioritized, concrete, and actionable recommendations
    to break decision bottlenecks identified by Scout and priced by Economist.
    
    Governance Constraints:
    - Strictly single-responsibility: Recommendation Formulation & Stakeholder Alignment only.
    - No decision detection (Scout's job).
    - No financial loss curves or breach probability calculus (Economist's job).
    - No bias checking or audit review (Auditor's job).
    - Returns output exclusively to the Orchestrator for DECIDE API Contract v2 compliance.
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

        logger.info(f"Initialized AdvocateAgent [Model: {self.model_name}, Provider: {self.provider}]")

    def _call_llm(self, prompt: str) -> AdvocateLLMExtractionResult:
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
                        {"role": "system", "content": ADVOCATE_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    response_format=AdvocateLLMExtractionResult,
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
                except ImportError:
                    raise ImportError("The 'langchain_google_genai' package is required for the Gemini/Google provider. Install via 'pip install langchain-google-genai'.")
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
                structured_llm = llm.with_structured_output(AdvocateLLMExtractionResult)
                result = structured_llm.invoke([
                    SystemMessage(content=ADVOCATE_SYSTEM_PROMPT),
                    HumanMessage(content=prompt)
                ])
                if isinstance(result, AdvocateLLMExtractionResult):
                    return result
                elif isinstance(result, dict):
                    return AdvocateLLMExtractionResult.model_validate(result)

        except Exception as e:
            errors.append(f"LangChain ({self.provider}) error: {str(e)}")

        # 3. If no LLM provider succeeded, raise an explicit exception
        err_msg = (
            f"LLM extraction failure for provider '{self.provider}': No configured LLM provider succeeded. "
            f"Details: {'; '.join(errors) if errors else 'No active API key configured.'}"
        )
        logger.error(err_msg)
        raise RuntimeError(err_msg)

    def _normalize_input(
        self,
        record: Union[AdvocateDecisionInput, Dict[str, Any], Any],
        metadata: Optional[Union[Dict[str, Any], Any]] = None
    ) -> AdvocateDecisionInput:
        """
        Normalizes various input formats (AdvocateDecisionInput, EconomistDecisionOutput, dicts)
        into a validated AdvocateDecisionInput instance.
        """
        if isinstance(record, AdvocateDecisionInput):
            return record

        combined_data: Dict[str, Any] = {}

        # 1. Extract from metadata if provided
        if metadata is not None:
            if hasattr(metadata, "model_dump"):
                combined_data.update(metadata.model_dump())
            elif isinstance(metadata, dict):
                combined_data.update(metadata)

        # 2. Extract from record
        if hasattr(record, "model_dump"):
            record_dict = record.model_dump()
            combined_data.update(record_dict)
        elif isinstance(record, dict):
            combined_data.update(record)

        # Unpack nested envelope keys if present
        for key in ("output", "economist_output", "data"):
            if key in combined_data and isinstance(combined_data[key], dict):
                for k, v in combined_data[key].items():
                    combined_data.setdefault(k, v)

        # Extract root cause string values if enums were passed
        if "primary_root_cause" in combined_data and hasattr(combined_data["primary_root_cause"], "value"):
            combined_data["primary_root_cause"] = combined_data["primary_root_cause"].value
        if "secondary_root_cause" in combined_data and hasattr(combined_data["secondary_root_cause"], "value"):
            combined_data["secondary_root_cause"] = combined_data["secondary_root_cause"].value

        # Set default root cause if not present
        if "primary_root_cause" not in combined_data or not combined_data["primary_root_cause"]:
            combined_data["primary_root_cause"] = "Process - Indecision"

        # Ensure risk_score and projected_loss_7_days exist
        if combined_data.get("risk_score") is None:
            combined_data["risk_score"] = 5.0
        if combined_data.get("projected_loss_7_days") is None:
            combined_data["projected_loss_7_days"] = float(combined_data.get("estimated_loss") or 0.0) * 2.5

        return AdvocateDecisionInput.model_validate(combined_data)

    def process_record(
        self,
        record: Union[AdvocateDecisionInput, Dict[str, Any], Any],
        metadata: Optional[Union[Dict[str, Any], Any]] = None
    ) -> AdvocateAgentResponse:
        """
        Executes the resolution recommendation pipeline for an incoming Decision Record.
        Combines structured LLM generation with deterministic Python heuristics.
        """
        current_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        decision_id = "DEC-UNKNOWN"

        try:
            # Step 1: Normalize and validate input
            decision = self._normalize_input(record, metadata)
            decision_id = decision.decision_id or "DEC-UNKNOWN"
            logger.info(f"Formulating resolution recommendations for Decision ID: {decision_id}")

            # Extract financial breakdown fields safely
            fb = decision.financial_breakdown or {}
            rev_loss = fb.get("revenue_loss") or 0.0
            sla_pen = fb.get("SLA_penalty") or 0.0
            ops_cost = fb.get("operational_cost") or 0.0
            churn_cost = fb.get("customer_churn_cost") or 0.0

            # Step 2: Build LLM Prompt
            safe_decision_id = str(decision_id).replace("{", "{{").replace("}", "}}")
            safe_title = (decision.title or "Pending Decision").replace("{", "{{").replace("}", "}}")
            safe_department = (decision.department or "Operations").replace("{", "{{").replace("}", "}}")
            safe_decision_type = (decision.decision_type or "General Decision").replace("{", "{{").replace("}", "}}")
            safe_business_unit = (decision.business_unit or "Corporate").replace("{", "{{").replace("}", "}}")
            safe_priority = (decision.priority or "Medium").replace("{", "{{").replace("}", "}}")
            safe_current_owner = (decision.current_owner or "Unassigned").replace("{", "{{").replace("}", "}}")
            safe_next_escalation = (decision.next_escalation or "None").replace("{", "{{").replace("}", "}}")

            raw_text = decision.raw_content if decision.raw_content is not None else (decision.title or "N/A")
            safe_content = raw_text.replace("{", "{{").replace("}", "}}")

            dep_str = ", ".join(decision.dependencies) if decision.dependencies else "None"
            safe_dependencies = str(dep_str).replace("{", "{{").replace("}", "}}")

            safe_risk_level = (decision.risk_level or "Medium").replace("{", "{{").replace("}", "}}")
            safe_primary_root_cause = (decision.primary_root_cause or "Process - Indecision").replace("{", "{{").replace("}", "}}")
            safe_secondary_root_cause = (decision.secondary_root_cause or "None").replace("{", "{{").replace("}", "}}")

            prompt = ADVOCATE_USER_PROMPT_TEMPLATE.format(
                decision_id=safe_decision_id,
                title=safe_title,
                department=safe_department,
                decision_type=safe_decision_type,
                business_unit=safe_business_unit,
                priority=safe_priority,
                sla_total_hours=decision.sla_total_hours if decision.sla_total_hours is not None else 72,
                elapsed_hours=decision.elapsed_hours or 0.0,
                current_owner=safe_current_owner,
                next_escalation=safe_next_escalation,
                dependencies=safe_dependencies,
                raw_content=safe_content,
                risk_score=decision.risk_score,
                risk_level=safe_risk_level,
                breach_probability=decision.breach_probability if decision.breach_probability is not None else 0.5,
                cost_per_day=decision.cost_per_day if decision.cost_per_day is not None else 0.0,
                estimated_loss=decision.estimated_loss if decision.estimated_loss is not None else 0.0,
                projected_loss_3_days=decision.projected_loss_3_days if decision.projected_loss_3_days is not None else decision.projected_loss_7_days * 0.5,
                projected_loss_7_days=decision.projected_loss_7_days,
                ROI_if_resolved=decision.ROI_if_resolved if decision.ROI_if_resolved is not None else decision.projected_loss_7_days,
                primary_root_cause=safe_primary_root_cause,
                secondary_root_cause=safe_secondary_root_cause,
                revenue_loss=rev_loss,
                SLA_penalty=sla_pen,
                operational_cost=ops_cost,
                customer_churn_cost=churn_cost
            )

            # Step 3: LLM Structured Output Extraction
            llm_result: AdvocateLLMExtractionResult = self._call_llm(prompt)

            # Step 4: Deterministic Python Heuristics
            # 4.1 Urgency mapping strictly from risk_score
            urgency: UrgencyLevel = map_risk_to_urgency(decision.risk_score)

            # 4.2 Recommendation formatting (sequential IDs, clamped cost, net_savings)
            top_3_recs = format_top_3_recommendations(
                candidates=llm_result.recommendations,
                projected_loss_7_days=decision.projected_loss_7_days,
                primary_root_cause=decision.primary_root_cause,
                risk_score=decision.risk_score
            )

            # 4.3 Stakeholders sanitization
            stakeholders = [s.strip() for s in llm_result.stakeholders if s.strip()]
            if not stakeholders:
                stakeholders = [decision.department or "Operations", "Executive Leadership"]

            # Step 5: Construct Final DECIDE API Contract v2 Payload
            final_action = llm_result.recommended_action.strip() if llm_result.recommended_action else ""
            if len(final_action) < 5:
                final_action = f"Execute recommended interventions to resolve {decision.primary_root_cause}."

            decision_output = AdvocateDecisionOutput(
                stakeholders=stakeholders,
                top_3_recommendations=top_3_recs,
                recommended_action=final_action,
                overall_urgency=urgency
            )

            # Calculate overall integer confidence score (0-100)
            avg_confidence = sum(r.confidence_score for r in top_3_recs) / float(len(top_3_recs))
            confidence_int = int(round(avg_confidence * 100))

            final_status = AgentStatus.SUCCESS
            if confidence_int < 50:
                final_status = AgentStatus.LOW_CONFIDENCE

            logger.info(
                f"Advocate resolution plan formulated for {decision_id}: "
                f"Urgency={urgency.value}, Top Action='{top_3_recs[0].action}', "
                f"Net Savings=${top_3_recs[0].net_savings:,.2f}"
            )

            return AdvocateAgentResponse(
                decision_id=decision_id,
                agent="Advocate",
                status=final_status,
                confidence=confidence_int,
                timestamp=current_time,
                reasoning=mask_pii(
                    f"Formulated 3 concrete interventions for root cause '{decision.primary_root_cause}' "
                    f"with {urgency.value} urgency (risk score {decision.risk_score:.1f}). "
                    f"{llm_result.reasoning}"
                ),
                data=decision_output,
                error=None
            )

        except Exception as e:
            error_trace = traceback.format_exc()
            logger.error(f"AdvocateAgent encountered unhandled exception for {decision_id}: {error_trace}")

            return AdvocateAgentResponse(
                decision_id=decision_id,
                agent="Advocate",
                status=AgentStatus.FAILED,
                confidence=0,
                timestamp=current_time,
                reasoning=f"Advocate execution error: {type(e).__name__} - {str(e)}",
                data=None,
                error=f"{type(e).__name__}: {str(e)}"
            )


def run_advocate_agent(
    decision_data: Union[AdvocateDecisionInput, Dict[str, Any], Any],
    metadata: Optional[Dict[str, Any]] = None,
    agent_instance: Optional[AdvocateAgent] = None
) -> Dict[str, Any]:
    """
    Standard top-level entrypoint invoked by the DECIDE Orchestrator for Advocate recommendations.
    
    Accepts AdvocateDecisionInput, EconomistDecisionOutput, or dictionary representations.
    Returns a standardized JSON-serializable dictionary matching DECIDE API Contract v2 schema.
    """
    agent = agent_instance or AdvocateAgent()
    
    try:
        response = agent.process_record(decision_data, metadata=metadata)
        return response.model_dump(mode="json")
    except Exception as e:
        current_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        fallback_id = "DEC-UNKNOWN"
        if isinstance(decision_data, dict):
            fallback_id = decision_data.get("decision_id", "DEC-UNKNOWN")
        elif hasattr(decision_data, "decision_id"):
            fallback_id = getattr(decision_data, "decision_id", "DEC-UNKNOWN")

        return AdvocateAgentResponse(
            decision_id=fallback_id,
            agent="Advocate",
            status=AgentStatus.FAILED,
            confidence=0,
            timestamp=current_time,
            reasoning=f"Critical Advocate Pipeline Failure: {str(e)}",
            data=None,
            error=f"{type(e).__name__}: {str(e)}"
        ).model_dump(mode="json")
