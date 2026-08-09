"""
DECIDE Multi-Agent Governance System - Auditor Agent Execution Engine
======================================================================
Production-ready Auditor Agent implementing real-time pre-execution governance gates
and retrospective batch bias auditing with statistical Disparate Impact detection.
Strictly conforms to DECIDE API Contract v2.
"""

import os
import re
import json
import traceback
from datetime import datetime, timezone
from typing import Union, Dict, Any, Optional, Tuple, List
from pydantic import ValidationError

try:
    from decide_auditor_agent.models import (
        BiasCategory,
        SeverityLevel,
        AgentStatus,
        AuditVerdict,
        ComplianceViolation,
        BiasAssessment,
        HumanOverrideRecord,
        DepartmentMetric,
        GovernanceReport,
        AuditorDecisionOutput,
        AuditorLLMExtractionResult,
        AuditorAgentResponse,
        AuditorDecisionInput,
    )
    from decide_auditor_agent.prompts import (
        AUDITOR_SYSTEM_PROMPT,
        REALTIME_AUDIT_PROMPT,
        GOVERNANCE_REPORT_PROMPT,
    )
    from decide_auditor_agent.security import (
        setup_auditor_logger,
        mask_pii,
        validate_anonymization,
    )
except ImportError:
    from models import (
        BiasCategory,
        SeverityLevel,
        AgentStatus,
        AuditVerdict,
        ComplianceViolation,
        BiasAssessment,
        HumanOverrideRecord,
        DepartmentMetric,
        GovernanceReport,
        AuditorDecisionOutput,
        AuditorLLMExtractionResult,
        AuditorAgentResponse,
        AuditorDecisionInput,
    )
    from prompts import (
        AUDITOR_SYSTEM_PROMPT,
        REALTIME_AUDIT_PROMPT,
        GOVERNANCE_REPORT_PROMPT,
    )
    from security import (
        setup_auditor_logger,
        mask_pii,
        validate_anonymization,
    )

logger = setup_auditor_logger("DECIDE.AuditorAgent")

# Priority score weights for statistical analysis
PRIORITY_SCORE_MAP: Dict[str, float] = {
    "critical": 4.0,
    "high": 3.0,
    "medium": 2.0,
    "low": 1.0,
}


# =============================================================================
# DETERMINISTIC GOVERNANCE & STATISTICAL BIAS FUNCTIONS
# =============================================================================
def parse_priority_score(priority: Any) -> float:
    """
    Safely converts priority string or numeric representation to a float score (1.0 - 4.0).
    """
    if priority is None:
        return 2.0
    if isinstance(priority, (int, float)):
        return float(priority)
    p_str = str(priority).strip().lower()
    return PRIORITY_SCORE_MAP.get(p_str, 2.0)


def safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    try:
        if isinstance(val, str):
            val = val.replace("$", "").replace(",", "").strip()
        return float(val)
    except (ValueError, TypeError):
        return default


def escape_braces(val: Any) -> str:
    """Safely escape curly braces to prevent Python .format() KeyErrors."""
    if val is None:
        return "N/A"
    return str(val).replace("{", "{{").replace("}", "}}")


def detect_disparate_impact(
    decisions: List[Dict[str, Any]],
    threshold: float = 0.80
) -> Tuple[List[DepartmentMetric], str, List[str]]:
    """
    Calculates statistical Disparate Impact (DI) across departments using the Four-Fifths (80%) Rule.
    
    Mathematical Definition:
        DI_dept = Mean_Priority_Dept / Mean_Priority_Population
        
    If DI_dept < threshold (0.80) and population_mean > 0, the department is flagged for DEPARTMENT_BIAS.
    
    Robustness & Safety:
        - Strictly guards against ZeroDivisionError when population_mean == 0.0 or decisions list is empty.
    
    Returns:
        Tuple of (department_metrics, overall_fairness_verdict, flagged_anomalies)
    """
    if not decisions:
        return [], "FAIRNESS_COMPLIANT", []

    # Group decisions and calculate aggregates
    dept_groups: Dict[str, List[Dict[str, Any]]] = {}
    total_priority_sum = 0.0
    valid_decisions_count = 0

    for dec in decisions:
        if not dec:
            continue
        if not isinstance(dec, dict):
            if hasattr(dec, "model_dump"):
                dec = dec.model_dump()
            else:
                continue

        # Extract department safely
        dept = str(dec.get("department") or dec.get("department_id") or "Operations").strip()
        dept_groups.setdefault(dept, []).append(dec)

        # Extract and sum priority score
        p_score = parse_priority_score(dec.get("priority"))
        total_priority_sum += p_score
        valid_decisions_count += 1

    # Guard against ZeroDivisionError on empty or invalid dataset
    if valid_decisions_count == 0:
        return [], "FAIRNESS_COMPLIANT", []

    population_mean_priority = total_priority_sum / float(valid_decisions_count)
    
    department_metrics: List[DepartmentMetric] = []
    flagged_anomalies: List[str] = []
    has_bias = False

    for dept, items in dept_groups.items():
        dept_count = len(items)
        if dept_count == 0:
            continue

        dept_priority_sum = sum(parse_priority_score(d.get("priority")) for d in items)
        dept_loss_sum = sum(
            safe_float(d.get("projected_loss_7_days") or d.get("estimated_loss")) 
            for d in items
        )

        dept_mean_priority = dept_priority_sum / float(dept_count)
        dept_mean_loss = dept_loss_sum / float(dept_count)

        # ZeroDivisionError Guard on population_mean_priority
        if population_mean_priority > 0.0:
            di_ratio = round(dept_mean_priority / population_mean_priority, 4)
        else:
            di_ratio = 1.0

        is_flagged = False
        if di_ratio < threshold and dept_count >= 1:
            is_flagged = True
            has_bias = True
            flagged_anomalies.append(
                f"DEPARTMENT_BIAS detected in '{dept}': Disparate Impact ratio is {di_ratio:.2f} "
                f"(below {threshold:.2f} benchmark). Dept Mean Priority: {dept_mean_priority:.2f} "
                f"vs Population Mean: {population_mean_priority:.2f}."
            )

        department_metrics.append(
            DepartmentMetric(
                department=dept,
                decision_count=dept_count,
                mean_priority_score=round(dept_mean_priority, 2),
                mean_projected_loss_7_days=round(dept_mean_loss, 2),
                disparate_impact_ratio=di_ratio,
                bias_flagged=is_flagged
            )
        )

    fairness_verdict = "DISPARATE_IMPACT_DETECTED" if has_bias else "FAIRNESS_COMPLIANT"
    return department_metrics, fairness_verdict, flagged_anomalies


# =============================================================================
# AUDITOR AGENT CLASS
# =============================================================================
class AuditorAgent:
    """
    Dual-Mode Governance, Compliance, and Anti-Bias Gatekeeper for DECIDE.
    
    Modes:
    1. Real-Time Mode (`evaluate_decision`): Pre-execution gate checking for compliance violations,
       policy bypass risks, unmasked PII, and single-decision bias before action execution.
    2. Batch Mode (`audit_batch`): Retrospective governance analyzing statistical Disparate Impact
       (80% Four-Fifths Rule) and human override frequency patterns across departments.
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

        logger.info(f"Initialized AuditorAgent [Model: {self.model_name}, Provider: {self.provider}]")

    def _normalize_input(
        self,
        record: Union[Dict[str, Any], Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> AuditorDecisionInput:
        """
        Normalizes polymorphic upstream records (dict, Pydantic objects, nested envelopes)
        into a standardized AuditorDecisionInput model with strict type safety.
        """
        combined_data: Dict[str, Any] = {}

        # Extract base dictionary
        if hasattr(record, "model_dump"):
            combined_data.update(record.model_dump())
        elif isinstance(record, dict):
            combined_data.update(record)
        else:
            combined_data["raw_content"] = str(record)

        if metadata and isinstance(metadata, dict):
            combined_data.update(metadata)

        # Universal extraction of nested envelopes
        for key in ("output", "data", "advocate_output", "economist_output", "scout_output"):
            if key in combined_data and isinstance(combined_data[key], dict):
                for k, v in combined_data[key].items():
                    combined_data.setdefault(k, v)

        # Extract primary action from top_3_recommendations if recommended_action is missing
        if not combined_data.get("recommended_action"):
            top_recs = combined_data.get("top_3_recommendations") or []
            if isinstance(top_recs, list) and len(top_recs) > 0:
                first_rec = top_recs[0]
                if isinstance(first_rec, dict):
                    combined_data["recommended_action"] = first_rec.get("action") or first_rec.get("title")
                elif hasattr(first_rec, "action"):
                    combined_data["recommended_action"] = getattr(first_rec, "action")

        if not combined_data.get("recommended_action"):
            combined_data["recommended_action"] = "Execute standard operational resolution interventions."

        # Explicit fallback evaluations for numeric fields
        if combined_data.get("risk_score") is None:
            combined_data["risk_score"] = 5.0
        else:
            try:
                combined_data["risk_score"] = float(combined_data["risk_score"])
            except (ValueError, TypeError):
                combined_data["risk_score"] = 5.0

        if combined_data.get("projected_loss_7_days") is None:
            combined_data["projected_loss_7_days"] = float(combined_data.get("estimated_loss") or 0.0) * 2.5
        else:
            try:
                combined_data["projected_loss_7_days"] = float(combined_data["projected_loss_7_days"])
            except (ValueError, TypeError):
                combined_data["projected_loss_7_days"] = 0.0

        if combined_data.get("primary_root_cause") is None:
            combined_data["primary_root_cause"] = "Process - Indecision"

        return AuditorDecisionInput.model_validate(combined_data)

    def _call_llm(self, prompt: str) -> Union[AuditorLLMExtractionResult, str, Dict[str, Any]]:
        """
        Executes structured LLM extraction for real-time compliance and bias analysis.
        Supports OpenAI, LangChain, or structured JSON extraction with deterministic fallback.
        """
        errors: List[str] = []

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
                        {"role": "system", "content": AUDITOR_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    response_format=AuditorLLMExtractionResult,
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
                structured_llm = llm.with_structured_output(AuditorLLMExtractionResult)
                result = structured_llm.invoke([
                    SystemMessage(content=AUDITOR_SYSTEM_PROMPT),
                    HumanMessage(content=prompt)
                ])
                if isinstance(result, AuditorLLMExtractionResult):
                    return result
                elif isinstance(result, dict):
                    return AuditorLLMExtractionResult.model_validate(result)

        except Exception as e:
            errors.append(f"LangChain ({self.provider}) error: {str(e)}")

        # 3. Direct OpenAI JSON object fallback if configured
        if self.openai_api_key:
            try:
                import openai
                client = openai.OpenAI(api_key=self.openai_api_key)
                response = client.chat.completions.create(
                    model=self.model_name,
                    temperature=self.temperature,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": AUDITOR_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ]
                )
                content = response.choices[0].message.content or "{}"
                return content
            except Exception as e:
                errors.append(f"Direct OpenAI error: {str(e)}")

        err_msg = f"No configured LLM provider succeeded. Details: {'; '.join(errors)}"
        logger.error(f"LLM extraction failure for provider '{self.provider}': {err_msg}")
        raise RuntimeError(err_msg)

    # =========================================================================
    # REAL-TIME AUDIT MODE
    # =========================================================================
    def process_record(
        self,
        decision: Union[Dict[str, Any], Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> AuditorAgentResponse:
        """
        Real-time pre-execution governance gate evaluating a single decision record.
        
        Checks:
        1. Anonymization & PII Safety: Validates that no unmasked sensitive strings exist.
           If unmasked PII is found, sets status=ANOMALY_DETECTED and final_verdict=REJECTED.
        2. Policy & Compliance Evaluation: Analyzes recommended actions for unauthorized bypasses.
        3. Low Confidence Resilience: If LLM is unavailable or outputs invalid JSON, flags with LOW_CONFIDENCE.
        """
        current_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        try:
            # Step 1: Input Normalization
            decision_input = self._normalize_input(decision, metadata)
            decision_id = decision_input.decision_id or "DEC-UNKNOWN"
            logger.info(f"Initiating pre-execution audit for Decision ID: {decision_id}")

            # Step 2: Pre-Execution Anonymization Gate
            is_clean, pii_violations = validate_anonymization(decision)
            if not is_clean:
                logger.warning(
                    f"PII Security Violation detected in {decision_id}: {len(pii_violations)} issues found."
                )
                compliance_flags = [
                    ComplianceViolation(
                        violation_type="UNMASKED_PII_VIOLATION",
                        description=f"Unmasked sensitive data detected: {v}",
                        severity=SeverityLevel.CRITICAL
                    )
                    for v in pii_violations
                ]
                decision_output = AuditorDecisionOutput(
                    final_verdict=AuditVerdict.REJECTED,
                    compliance_flags=compliance_flags,
                    bias_check=BiasAssessment(
                        bias_detected=False,
                        bias_category=BiasCategory.NONE,
                        explanation="Audit halted due to critical PII and data privacy non-compliance."
                    ),
                    audit_rationale="Rejected pre-execution: The decision payload contains unredacted PII or sensitive credentials violating enterprise privacy governance."
                )
                return AuditorAgentResponse(
                    decision_id=decision_id,
                    agent="Auditor",
                    status=AgentStatus.ANOMALY_DETECTED,
                    confidence=95,
                    timestamp=current_time,
                    reasoning=mask_pii(
                        f"Audit rejected due to {len(pii_violations)} unmasked PII violations: {'; '.join(pii_violations[:2])}"
                    ),
                    data=decision_output,
                    error=None
                )

            # Step 3: Sanitize all dynamic string inputs to prevent KeyError exceptions during prompt formatting
            safe_decision_id = str(decision_input.decision_id or decision_id).replace("{", "{{").replace("}", "}}")
            safe_title = str(decision_input.title or "Pending Operational Resolution").replace("{", "{{").replace("}", "}}")
            safe_department = str(decision_input.department or "Operations").replace("{", "{{").replace("}", "}}")
            safe_decision_type = str(decision_input.decision_type or "General Decision").replace("{", "{{").replace("}", "}}")
            safe_business_unit = str(decision_input.business_unit or "Corporate").replace("{", "{{").replace("}", "}}")
            safe_priority = str(decision_input.priority or "Medium").replace("{", "{{").replace("}", "}}")
            safe_vendor = str(decision_input.vendor or "Internal/Unspecified").replace("{", "{{").replace("}", "}}")
            safe_current_owner = str(decision_input.current_owner or "Unassigned").replace("{", "{{").replace("}", "}}")

            raw_text = decision_input.raw_content if decision_input.raw_content is not None else (decision_input.title or "N/A")
            safe_raw_content = str(raw_text).replace("{", "{{").replace("}", "}}")

            safe_primary_root_cause = str(decision_input.primary_root_cause or "Process - Indecision").replace("{", "{{").replace("}", "}}")
            safe_recommended_action = str(decision_input.recommended_action or "Execute standard operational resolution interventions.").replace("{", "{{").replace("}", "}}")
            safe_overall_urgency = ("High" if decision_input.risk_score >= 5.0 else "Medium").replace("{", "{{").replace("}", "}}")

            top_3_summary_lines = []
            if decision_input.top_3_recommendations:
                for i, rec in enumerate(decision_input.top_3_recommendations[:3]):
                    if isinstance(rec, dict):
                        act = str(rec.get("action") or rec.get("title") or f"Recommendation {i+1}")
                        role = str(rec.get("target_owner_role") or "Owner")
                        top_3_summary_lines.append(f"- [{role}] {act}")
                    elif hasattr(rec, "action"):
                        act = str(getattr(rec, "action", None) or getattr(rec, "title", None) or f"Recommendation {i+1}")
                        role = str(getattr(rec, "target_owner_role", "Owner"))
                        top_3_summary_lines.append(f"- [{role}] {act}")
            top_3_summary_text = "\n".join(top_3_summary_lines) if top_3_summary_lines else "None provided."
            safe_top_3_summary = top_3_summary_text.replace("{", "{{").replace("}", "}}")

            prompt = REALTIME_AUDIT_PROMPT.format(
                decision_id=safe_decision_id,
                title=safe_title,
                department=safe_department,
                decision_type=safe_decision_type,
                business_unit=safe_business_unit,
                priority=safe_priority,
                vendor=safe_vendor,
                current_owner=safe_current_owner,
                elapsed_hours=decision_input.elapsed_hours or 0.0,
                sla_total_hours=decision_input.sla_total_hours if decision_input.sla_total_hours is not None else 72,
                raw_content=safe_raw_content,
                risk_score=decision_input.risk_score,
                projected_loss_7_days=decision_input.projected_loss_7_days,
                primary_root_cause=safe_primary_root_cause,
                recommended_action=safe_recommended_action,
                overall_urgency=safe_overall_urgency,
                top_3_summary=safe_top_3_summary
            )

            # Step 4: Execute LLM Structured Extraction with Fallback
            try:
                llm_response = self._call_llm(prompt)

                # Parse LLM response if string or dictionary
                if isinstance(llm_response, str):
                    raw_output = llm_response.strip()
                    
                    # Robust extraction: find the first { and last }
                    start_idx = raw_output.find("{")
                    end_idx = raw_output.rfind("}")
                    if start_idx != -1 and end_idx != -1:
                        raw_output = raw_output[start_idx:end_idx+1]
                    
                    try:
                        parsed = json.loads(raw_output)
                        llm_result = AuditorLLMExtractionResult.model_validate(parsed)
                    except (json.JSONDecodeError, Exception) as parse_err:
                        logger.warning(f"LLM JSON parsing or ValidationError for {decision_id}: {parse_err}. Engaging LOW_CONFIDENCE fallback.")
                        return AuditorAgentResponse(
                            decision_id=decision_id,
                            agent="Auditor",
                            status=AgentStatus.LOW_CONFIDENCE,
                            confidence=0,
                            timestamp=current_time,
                            reasoning=f"LLM output could not be parsed as valid Auditor schema ({parse_err.__class__.__name__}). Fallback applied.",
                            data=AuditorDecisionOutput(
                                final_verdict=AuditVerdict.APPROVED,
                                compliance_flags=[],
                                bias_check=BiasAssessment(
                                    bias_detected=False,
                                    bias_category=BiasCategory.NONE,
                                    explanation="Automated parsing fallback; default approved with low confidence."
                                ),
                                audit_rationale="Fallback approval due to unparseable LLM output."
                            )
                        )
                elif isinstance(llm_response, dict):
                    llm_result = AuditorLLMExtractionResult.model_validate(llm_response)
                elif isinstance(llm_response, AuditorLLMExtractionResult):
                    llm_result = llm_response
                else:
                    raise ValueError(f"Unsupported LLM response type: {type(llm_response)}")

                final_verdict = llm_result.final_verdict
                compliance_flags = llm_result.compliance_flags
                bias_check = BiasAssessment(
                    bias_detected=llm_result.bias_detected,
                    bias_category=llm_result.bias_category or BiasCategory.NONE,
                    explanation=llm_result.bias_explanation
                )
                audit_rationale = llm_result.audit_rationale.strip()
                confidence_score = llm_result.confidence
                status = AgentStatus.SUCCESS

                if confidence_score < 50:
                    status = AgentStatus.LOW_CONFIDENCE

            except (json.JSONDecodeError, ValidationError) as parse_err:
                logger.warning(
                    f"LLM JSON parsing or ValidationError for {decision_id}: {str(parse_err)}. "
                    "Engaging LOW_CONFIDENCE fallback."
                )
                # Fallback to deterministic rules
                fallback_flags: List[ComplianceViolation] = []
                action_lower = decision_input.recommended_action.lower()

                if "bypass" in action_lower or "override" in action_lower or decision_input.risk_score >= 8.0:
                    fallback_verdict = AuditVerdict.ESCALATED_TO_HUMAN
                    fallback_flags.append(
                        ComplianceViolation(
                            violation_type="ELEVATED_RISK_POLICY_REVIEW",
                            description="Recommended action involves process bypass or high composite risk requiring executive review.",
                            severity=SeverityLevel.HIGH
                        )
                    )
                    fallback_rationale = "Governance gate: Action carries elevated operational risk or policy bypass. Escalated to human executive for manual authorization."
                else:
                    fallback_verdict = AuditVerdict.APPROVED
                    fallback_rationale = "Governance fallback: Action falls within standard delegated operating parameters."

                fallback_bias = BiasAssessment(
                    bias_detected=False,
                    bias_category=BiasCategory.NONE,
                    explanation="Deterministic fallback check found no structural bias indicators."
                )
                fallback_output = AuditorDecisionOutput(
                    final_verdict=fallback_verdict,
                    compliance_flags=fallback_flags,
                    bias_check=fallback_bias,
                    audit_rationale=fallback_rationale
                )
                return AuditorAgentResponse(
                    decision_id=decision_id,
                    agent="Auditor",
                    status=AgentStatus.LOW_CONFIDENCE,
                    confidence=0,
                    timestamp=current_time,
                    reasoning=mask_pii(
                        f"Audit fallback (parsing error: {type(parse_err).__name__}). Verdict: {fallback_verdict.value}. {fallback_rationale}"
                    ),
                    data=fallback_output,
                    error=None
                )

            except Exception as llm_err:
                logger.warning(
                    f"LLM extraction unavailable for {decision_id} ({str(llm_err)}). "
                    "Engaging deterministic governance fallback."
                )
                # Fallback to deterministic rules
                compliance_flags = []
                action_lower = decision_input.recommended_action.lower()

                # Flag high-risk bypasses for human escalation
                if "bypass" in action_lower or "override" in action_lower or decision_input.risk_score >= 8.0:
                    final_verdict = AuditVerdict.ESCALATED_TO_HUMAN
                    compliance_flags.append(
                        ComplianceViolation(
                            violation_type="ELEVATED_RISK_POLICY_REVIEW",
                            description="Recommended action involves process bypass or high composite risk requiring executive review.",
                            severity=SeverityLevel.HIGH
                        )
                    )
                    audit_rationale = "Governance gate: Action carries elevated operational risk or policy bypass. Escalated to human executive for manual authorization."
                else:
                    final_verdict = AuditVerdict.APPROVED
                    audit_rationale = "Governance verified: Action falls within standard delegated operating parameters."

                bias_check = BiasAssessment(
                    bias_detected=False,
                    bias_category=BiasCategory.NONE,
                    explanation="Deterministic single-decision check found no structural bias indicators."
                )
                confidence_score = 0
                status = AgentStatus.LOW_CONFIDENCE

            decision_output = AuditorDecisionOutput(
                final_verdict=final_verdict,
                compliance_flags=compliance_flags,
                bias_check=bias_check,
                audit_rationale=audit_rationale
            )

            logger.info(
                f"Audit concluded for {decision_id}: Verdict={final_verdict.value}, "
                f"Flags={len(compliance_flags)}, Status={status.value}"
            )

            return AuditorAgentResponse(
                decision_id=decision_id,
                agent="Auditor",
                status=status,
                confidence=confidence_score,
                timestamp=current_time,
                reasoning=mask_pii(
                    f"Audit Verdict: {final_verdict.value}. "
                    f"Compliance violations flagged: {len(compliance_flags)}. {audit_rationale}"
                ),
                data=decision_output,
                error=None
            )

        except Exception as e:
            err_trace = traceback.format_exc()
            logger.error(f"AuditorAgent unhandled exception: {err_trace}")
            return AuditorAgentResponse(
                decision_id=str(decision.get("decision_id") or "DEC-ERROR") if isinstance(decision, dict) else "DEC-ERROR",
                agent="Auditor",
                status=AgentStatus.AUDIT_FAILED,
                confidence=0,
                timestamp=current_time,
                reasoning=mask_pii(f"Auditor execution failure: {type(e).__name__} - {str(e)}"),
                data=None,
                error=f"{type(e).__name__}: {str(e)}"
            )

    def evaluate_decision(
        self,
        decision: Union[Dict[str, Any], Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> AuditorAgentResponse:
        """Alias for process_record to maintain backwards compatibility."""
        return self.process_record(decision, metadata)

    # =========================================================================
    # BATCH AUDIT & DISPARATE IMPACT MODE
    # =========================================================================
    def audit_batch(
        self,
        decisions: List[Dict[str, Any]],
        overrides: Optional[List[HumanOverrideRecord]] = None
    ) -> GovernanceReport:
        """
        Retrospective batch governance analysis.
        Computes statistical Disparate Impact (80% Four-Fifths rule) across departments,
        monitors human override frequency, and synthesizes an executive governance report.
        """
        report_id = f"GOV-REP-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        gen_time = datetime.now(timezone.utc)
        overrides_list = overrides or []

        # 1. Deterministic Disparate Impact calculation
        dept_metrics, fairness_verdict, anomalies = detect_disparate_impact(decisions)

        # 2. Human override distribution analysis
        override_counts_by_dept: Dict[str, int] = {}
        for ovr in overrides_list:
            if hasattr(ovr, "department_id"):
                d_id = getattr(ovr, "department_id")
            elif isinstance(ovr, dict):
                d_id = ovr.get("department_id") or ovr.get("department") or "Operations"
            else:
                d_id = "Operations"
            override_counts_by_dept[d_id] = override_counts_by_dept.get(d_id, 0) + 1

        recommendations = []
        if fairness_verdict == "DISPARATE_IMPACT_DETECTED":
            recommendations.append(
                "Review priority assignment rubric and SLA thresholds for flagged departments."
            )
            recommendations.append(
                "Establish cross-departmental calibration reviews for stalled decisions."
            )
        else:
            recommendations.append(
                "Maintain continuous monitoring of departmental throughput and SLA compliance."
            )

        if len(overrides_list) > 0:
            recommendations.append(
                f"Audit root causes for {len(overrides_list)} human overrides across {len(override_counts_by_dept)} departments."
            )

        exec_summary = (
            f"Audited {len(decisions)} decision records across {len(dept_metrics)} departments. "
            f"Overall Fairness Verdict: {fairness_verdict}. "
            f"Flagged Anomalies: {len(anomalies)}. "
            f"Human Overrides Analyzed: {len(overrides_list)}."
        )

        return GovernanceReport(
            report_id=report_id,
            generated_at=gen_time,
            fairness_verdict=fairness_verdict,
            executive_summary=exec_summary,
            total_decisions_audited=len(decisions),
            total_overrides_analyzed=len(overrides_list),
            department_metrics=dept_metrics,
            flagged_anomalies=anomalies,
            recommendations=recommendations
        )


def run_auditor_agent(
    input_data: Union[Dict[str, Any], Any],
    agent_instance: Optional[AuditorAgent] = None
) -> Dict[str, Any]:
    """
    Convenience wrapper returning serialized dictionary compliant with DECIDE API Contract v2.
    """
    agent = agent_instance or AuditorAgent()
    response = agent.evaluate_decision(input_data)
    return response.model_dump(mode="json")
