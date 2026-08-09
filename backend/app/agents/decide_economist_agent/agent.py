"""
DECIDE Multi-Agent Governance System - Economist Agent Execution Engine
=======================================================================
Production-grade Economist Agent implementation responsible for calculating
financial delay economics, SLA breach probabilities, exponential cost growth,
and standardized root-cause taxonomy assignment.
"""

import os
import math
import json
import traceback
from datetime import datetime, timezone
from typing import Union, Dict, Any, Optional, Tuple, List

from decide_economist_agent.models import (
    AgentStatus,
    RiskLevelEnum,
    RootCauseEnum,
    FinancialBreakdown,
    EconomistDecisionOutput,
    EconomistLLMExtractionResult,
    DecisionRecordInput,
    EconomistAgentResponse,
)
from decide_economist_agent.prompts import (
    ECONOMIST_SYSTEM_PROMPT,
    ECONOMIST_USER_PROMPT_TEMPLATE,
)
from decide_economist_agent.security import setup_economist_logger, mask_pii

logger = setup_economist_logger("DECIDE.EconomistAgent")

# =============================================================================
# HYBRID COST MODEL: Deterministic Baseline Cost Matrix
# =============================================================================
# Guaranteed fallback base cost per day mapped to (decision_type, priority).
# Overridden if the LLM extracts an explicit monetary deal size from unstructured text.
BASE_COST_MATRIX: Dict[Tuple[str, str], float] = {
    # Specific Domain Overrides
    ("Compliance Audit", "Critical"): 25000.0,
    ("Process Change", "Critical"): 15000.0,
    ("Campaign Launch", "Critical"): 25000.0,
    ("Policy Change", "Critical"): 10000.0,
}

PRIORITY_DEFAULT_COSTS: Dict[str, float] = {
    "Low": 0.0,
    "Medium": 500.0,
    "High": 2000.0,
    "Critical": 10000.0,
}


def get_fallback_base_cost(decision_type: str, priority: str) -> float:
    """Retrieves deterministic base cost from baseline matrix with priority fallback."""
    # Check specific tuple override
    norm_decision_type = decision_type.strip()
    norm_priority = priority.strip().capitalize()
    
    if (norm_decision_type, norm_priority) in BASE_COST_MATRIX:
        return BASE_COST_MATRIX[(norm_decision_type, norm_priority)]
    
    # Priority default fallback
    return PRIORITY_DEFAULT_COSTS.get(norm_priority, 500.0)


# =============================================================================
# MATHEMATICAL FRAMEWORK: Continuous Delay Economics & Logistic Breach
# =============================================================================
def calculate_economist_metrics(
    elapsed_hours: float, 
    sla_total_hours: float, 
    priority: str, 
    base_cost: float
) -> Dict[str, float]:
    """
    Computes continuous growth metrics, logistic breach probability, and definite
    integral cumulative losses based on priority and elapsed time.
    """
    # 1. Parameter Mapping based on Priority
    k_map = {"Critical": 0.5, "High": 0.3, "Medium": 0.2, "Low": 0.1}
    alpha_map = {"Critical": 1.5, "High": 1.2, "Medium": 0.8, "Low": 0.5}
    
    norm_priority = priority.strip().capitalize()
    k = k_map.get(norm_priority, 0.2)
    alpha = alpha_map.get(norm_priority, 0.8)
    
    # Safe denominator variable for SLA hours
    safe_sla = max(0.1, float(sla_total_hours))
    elapsed = max(0.0, float(elapsed_hours))
    
    # 2. Breach Probability (Deterministic short-circuit for blown SLA; Logistic Curve otherwise)
    if elapsed >= safe_sla:
        breach_prob = 1.0
    else:
        exponent = max(-100.0, min(100.0, -k * (elapsed - safe_sla)))
        breach_prob = 1.0 / (1.0 + math.exp(exponent))
    
    # 3. Cost Per Day (Exponential Growth with safety cap at 700 to prevent MathOverflowError)
    exp_growth = min(700.0, alpha * (elapsed / safe_sla))
    cost_per_day = base_cost * math.exp(exp_growth)
    
    # 4. Estimated Cumulative Loss & Projected Losses (Definite Integral Solution with safety cap)
    if alpha > 0 and safe_sla > 0:
        estimated_loss = ((base_cost * safe_sla) / (24.0 * alpha)) * (math.exp(exp_growth) - 1.0)
        
        # Projected Loss in 3 and 7 Days (+72h and +168h with safety cap)
        projected_hours_3 = elapsed + 72.0
        exp_proj_3 = min(700.0, alpha * (projected_hours_3 / safe_sla))
        projected_loss_3_days = ((base_cost * safe_sla) / (24.0 * alpha)) * (math.exp(exp_proj_3) - 1.0)
        
        projected_hours_7 = elapsed + 168.0
        exp_proj_7 = min(700.0, alpha * (projected_hours_7 / safe_sla))
        projected_loss_7_days = ((base_cost * safe_sla) / (24.0 * alpha)) * (math.exp(exp_proj_7) - 1.0)
    else:
        # Linear cost growth integral when alpha == 0.0 or safe_sla <= 0
        estimated_loss = (base_cost * elapsed) / 24.0
        projected_loss_3_days = (base_cost * (elapsed + 72.0)) / 24.0
        projected_loss_7_days = (base_cost * (elapsed + 168.0)) / 24.0

    # 6. Composite Risk Score (Weighted 0-10 Scale)
    w_prob, w_fin = 0.6, 0.4
    max_loss_threshold = max(1.0, base_cost * 10.0)
    normalized_loss = min(1.0, estimated_loss / max_loss_threshold)
    risk_score = min(10.0, (w_prob * breach_prob * 10.0) + (w_fin * normalized_loss * 10.0))

    return {
        "breach_probability": round(breach_prob, 4),
        "risk_score": round(risk_score, 1),
        "cost_per_day": round(cost_per_day, 2),
        "estimated_loss": round(estimated_loss, 2),
        "projected_loss_3_days": round(projected_loss_3_days, 2),
        "projected_loss_7_days": round(projected_loss_7_days, 2)
    }


def determine_risk_level(risk_score: float) -> str:
    """Calculates qualitative risk tier deterministically based on mathematical risk score."""
    if risk_score < 4.0:
        return "Low"
    elif risk_score < 7.0:
        return "Medium"
    else:
        return "High"


def allocate_financial_breakdown(
    estimated_loss: float,
    department: Optional[str] = None,
    decision_type: Optional[str] = None,
    elapsed_hours: float = 0.0,
    sla_total_hours: float = 0.0
) -> FinancialBreakdown:
    """
    Deterministically partitions estimated_loss into financial sub-components
    based on domain department and decision type, ensuring the sum exactly equals estimated_loss.
    Enforces a temporal gate: if elapsed_hours < sla_total_hours, SLA_penalty is forced to 0.0
    and reallocated into operational_cost.
    """
    total = max(0.0, float(estimated_loss))
    if total == 0.0:
        return FinancialBreakdown(
            revenue_loss=0.0,
            SLA_penalty=0.0,
            operational_cost=0.0,
            customer_churn_cost=0.0
        )

    dept = (department or "").strip().lower()
    dtype = (decision_type or "").strip().lower()

    # Determine distribution weights based on department and decision type
    if any(k in dept for k in ["sales", "marketing"]) or any(k in dtype for k in ["campaign", "pricing"]):
        w_rev, w_sla, w_ops, w_churn = 0.60, 0.00, 0.15, 0.25
    elif any(k in dept for k in ["it", "operations", "engineering"]) or any(k in dtype for k in ["tool", "process", "outage", "system"]):
        w_rev, w_sla, w_ops, w_churn = 0.25, 0.05, 0.55, 0.15
    elif any(k in dept for k in ["legal", "hr", "compliance"]) or any(k in dtype for k in ["audit", "compliance", "policy", "regulatory"]):
        w_rev, w_sla, w_ops, w_churn = 0.10, 0.45, 0.35, 0.10
    elif any(k in dept for k in ["finance", "procurement"]) or any(k in dtype for k in ["budget", "vendor", "contract"]):
        w_rev, w_sla, w_ops, w_churn = 0.40, 0.15, 0.35, 0.10
    else:
        w_rev, w_sla, w_ops, w_churn = 0.35, 0.15, 0.35, 0.15

    # Temporal Gate: If SLA is not breached, reallocate SLA_penalty weight to operational_cost
    if elapsed_hours < sla_total_hours:
        w_ops += w_sla
        w_sla = 0.0

    rev = round(total * w_rev, 2)
    sla = round(total * w_sla, 2)
    ops = round(total * w_ops, 2)
    
    # Handle floating-point rounding if subtotal exceeds total
    subtotal = round(rev + sla + ops, 2)
    if subtotal > total:
        diff = round(subtotal - total, 2)
        # Adjust the largest component down to absorb the difference
        if ops >= rev and ops >= sla:
            ops = round(max(0.0, ops - diff), 2)
        elif rev >= ops and rev >= sla:
            rev = round(max(0.0, rev - diff), 2)
        else:
            sla = round(max(0.0, sla - diff), 2)
        subtotal = round(rev + sla + ops, 2)

    # Reconcile customer churn cost as the remainder to guarantee sum(breakdown) == total
    churn = round(max(0.0, total - subtotal), 2)

    return FinancialBreakdown(
        revenue_loss=rev,
        SLA_penalty=sla,
        operational_cost=ops,
        customer_churn_cost=churn
    )


class EconomistAgent:
    """
    The Economist Agent prices the financial delay of decisions and computes SLA breach risk.
    
    Governance Constraints:
    - Strictly single-responsibility: Pricing and Risk Modeling only.
    - No decision detection (Scout's job).
    - No action recommendation or message drafting (Advocate's job).
    - No bias checking or audit review (Auditor's job).
    - Returns output exclusively to the Orchestrator for PATCH /v1/decisions/{decision_id}.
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

        logger.info(f"Initialized EconomistAgent [Model: {self.model_name}, Provider: {self.provider}]")

    def _call_llm(self, prompt: str) -> EconomistLLMExtractionResult:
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
                        {"role": "system", "content": ECONOMIST_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    response_format=EconomistLLMExtractionResult,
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
                structured_llm = llm.with_structured_output(EconomistLLMExtractionResult)
                result = structured_llm.invoke([
                    SystemMessage(content=ECONOMIST_SYSTEM_PROMPT),
                    HumanMessage(content=prompt)
                ])
                if isinstance(result, EconomistLLMExtractionResult):
                    return result
                elif isinstance(result, dict):
                    return EconomistLLMExtractionResult.model_validate(result)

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
        record: Union[DecisionRecordInput, Dict[str, Any]]
    ) -> EconomistAgentResponse:
        """
        Executes the pricing and risk modeling pipeline for an incoming Decision Record.
        Combines qualitative LLM extraction with deterministic calculus functions.
        """
        # Normalize input into DecisionRecordInput
        if isinstance(record, dict):
            decision = DecisionRecordInput.model_validate(record)
        else:
            decision = record

        current_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        logger.info(f"Processing financial delay modeling for Decision ID: {decision.decision_id}")

        try:
            # Sanitize dynamic string inputs to prevent KeyError exceptions during prompt formatting
            safe_decision_id = (decision.decision_id or "").replace("{", "{{").replace("}", "}}")
            safe_title = (decision.title or "").replace("{", "{{").replace("}", "}}")
            safe_department = (decision.department or "").replace("{", "{{").replace("}", "}}")
            safe_decision_type = (decision.decision_type or "").replace("{", "{{").replace("}", "}}")
            safe_business_unit = (decision.business_unit or "").replace("{", "{{").replace("}", "}}")
            safe_priority = (decision.priority or "").replace("{", "{{").replace("}", "}}")
            safe_current_owner = (decision.current_owner or "Unassigned").replace("{", "{{").replace("}", "}}")
            safe_next_escalation = (decision.next_escalation or "None").replace("{", "{{").replace("}", "}}")
            
            raw_text = decision.raw_content if decision.raw_content is not None else (decision.title or "")
            safe_raw_content = raw_text.replace("{", "{{").replace("}", "}}")
            
            dep_str = ", ".join(decision.dependencies) if decision.dependencies else "None"
            safe_dependencies = str(dep_str).replace("{", "{{").replace("}", "}}")

            # Format prompt for LLM qualitative extraction
            prompt = ECONOMIST_USER_PROMPT_TEMPLATE.format(
                decision_id=safe_decision_id,
                title=safe_title,
                department=safe_department,
                decision_type=safe_decision_type,
                business_unit=safe_business_unit,
                priority=safe_priority,
                sla_total_hours=decision.sla_total_hours,
                elapsed_hours=decision.elapsed_hours,
                current_owner=safe_current_owner,
                next_escalation=safe_next_escalation,
                dependencies=safe_dependencies,
                raw_content=safe_raw_content
            )

            # Step 1: Qualitative LLM extraction
            llm_result: EconomistLLMExtractionResult = self._call_llm(prompt)

            # Step 2: Hybrid Cost Routing
            fallback_cost = get_fallback_base_cost(decision.decision_type, decision.priority)
            if llm_result.explicit_base_cost is not None and llm_result.explicit_base_cost > 0:
                base_cost = float(llm_result.explicit_base_cost)
                logger.info(f"Using dynamically extracted base cost: ${base_cost:,.2f}")
            else:
                base_cost = fallback_cost
                logger.info(f"Using deterministic baseline matrix cost: ${base_cost:,.2f}")

            # Step 3: Run Continuous Mathematical Calculus Framework
            metrics = calculate_economist_metrics(
                elapsed_hours=decision.elapsed_hours,
                sla_total_hours=decision.sla_total_hours,
                priority=decision.priority,
                base_cost=base_cost
            )
            calculated_risk_level = determine_risk_level(metrics["risk_score"])

            # Step 4: Deterministic Financial Breakdown Allocation (Reconciled to estimated_loss with Temporal Gate)
            estimated_loss = metrics["estimated_loss"]
            financial_breakdown = allocate_financial_breakdown(
                estimated_loss=estimated_loss,
                department=decision.department,
                decision_type=decision.decision_type,
                elapsed_hours=decision.elapsed_hours,
                sla_total_hours=decision.sla_total_hours
            )

            # Step 5: ROI if Resolved (Avoided 7-day cumulative decay + immediate return)
            roi_if_resolved = round(
                max(
                    metrics["projected_loss_7_days"] - estimated_loss, 
                    base_cost * 0.25, 
                    500.0 if base_cost > 0 else 0.0
                ), 
                2
            )

            # Step 6: Construct Final API-Compliant Output
            output = EconomistDecisionOutput(
                breach_probability=metrics["breach_probability"],
                risk_score=metrics["risk_score"],
                risk_level=calculated_risk_level,
                business_risk=llm_result.business_risk,
                compliance_risk=llm_result.compliance_risk,
                reputation_risk=llm_result.reputation_risk,
                prediction_confidence=llm_result.prediction_confidence,
                cost_per_day=metrics["cost_per_day"],
                estimated_loss=metrics["estimated_loss"],
                projected_loss_3_days=metrics["projected_loss_3_days"],
                projected_loss_7_days=metrics["projected_loss_7_days"],
                financial_breakdown=financial_breakdown,
                ROI_if_resolved=roi_if_resolved,
                primary_root_cause=llm_result.primary_root_cause,
                secondary_root_cause=llm_result.secondary_root_cause
            )

            # Confidence on 0-100 integer scale
            confidence_score = int(round(llm_result.prediction_confidence * 100))

            logger.info(
                f"Financial delay pricing complete for {decision.decision_id}: "
                f"Breach Prob={metrics['breach_probability']:.2%}, Estimated Loss=${metrics['estimated_loss']:,.2f}"
            )

            return EconomistAgentResponse(
                decision_id=decision.decision_id,
                agent="Economist",
                status=AgentStatus.SUCCESS,
                confidence=confidence_score,
                timestamp=current_time,
                reasoning=mask_pii(
                    f"Priced delay with base cost ${base_cost:,.2f}/day. "
                    f"Identified primary root cause '{llm_result.primary_root_cause.value}' "
                    f"and secondary '{llm_result.secondary_root_cause.value}'. {llm_result.reasoning}"
                ),
                output=output
            )

        except Exception as e:
            # Fail gracefully: Catch exception, set FAILED status, put pristine error in reasoning
            error_trace = traceback.format_exc()
            logger.error(f"EconomistAgent encountered unhandled exception for {decision.decision_id}: {error_trace}")
            
            return EconomistAgentResponse(
                decision_id=decision.decision_id,
                agent="Economist",
                status=AgentStatus.FAILED,
                confidence=0,
                timestamp=current_time,
                reasoning=f"Economist execution error: {type(e).__name__} - {str(e)}",
                output=None
            )


def run_economist_agent(
    decision_data: Union[DecisionRecordInput, Dict[str, Any]],
    agent_instance: Optional[EconomistAgent] = None
) -> Dict[str, Any]:
    """
    Standard top-level entrypoint invoked by the DECIDE Orchestrator for Economist pricing.
    
    Accepts DecisionRecordInput or dictionary representation.
    Returns a standardized JSON-serializable dictionary matching Section 3 schema.
    """
    agent = agent_instance or EconomistAgent()
    
    try:
        if isinstance(decision_data, dict):
            record = DecisionRecordInput.model_validate(decision_data)
        elif isinstance(decision_data, DecisionRecordInput):
            record = decision_data
        else:
            raise TypeError(f"Unsupported input type for Economist: {type(decision_data)}")

        response = agent.process_record(record)
        return response.model_dump(mode="json")

    except Exception as e:
        current_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        fallback_id = decision_data.get("decision_id", "DEC-UNKNOWN") if isinstance(decision_data, dict) else getattr(decision_data, "decision_id", "DEC-UNKNOWN")
        return EconomistAgentResponse(
            decision_id=fallback_id,
            agent="Economist",
            status=AgentStatus.FAILED,
            confidence=0,
            timestamp=current_time,
            reasoning=f"Critical Pricing Pipeline Failure: {str(e)}",
            output=None
        ).model_dump(mode="json")
