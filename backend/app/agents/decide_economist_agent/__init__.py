"""
DECIDE Multi-Agent Governance System - Economist Agent Package
==============================================================
Provides mathematical continuous delay modeling, SLA breach probability calculations,
and structured root cause taxonomy classification.
"""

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
from decide_economist_agent.agent import (
    EconomistAgent,
    calculate_economist_metrics,
    determine_risk_level,
    allocate_financial_breakdown,
    get_fallback_base_cost,
    run_economist_agent,
    BASE_COST_MATRIX,
)

__all__ = [
    "AgentStatus",
    "RiskLevelEnum",
    "RootCauseEnum",
    "FinancialBreakdown",
    "EconomistDecisionOutput",
    "EconomistLLMExtractionResult",
    "DecisionRecordInput",
    "EconomistAgentResponse",
    "ECONOMIST_SYSTEM_PROMPT",
    "ECONOMIST_USER_PROMPT_TEMPLATE",
    "EconomistAgent",
    "calculate_economist_metrics",
    "determine_risk_level",
    "allocate_financial_breakdown",
    "get_fallback_base_cost",
    "run_economist_agent",
    "BASE_COST_MATRIX",
]
