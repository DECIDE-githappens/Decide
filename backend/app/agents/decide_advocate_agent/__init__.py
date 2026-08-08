"""
DECIDE Multi-Agent Governance System - Advocate Agent Package
=============================================================
Provides concrete, prioritized resolution recommendations for decision bottlenecks,
stakeholder alignment identification, and deterministic net savings and urgency modeling.
"""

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
from decide_advocate_agent.agent import (
    AdvocateAgent,
    map_risk_to_urgency,
    calculate_net_savings,
    format_top_3_recommendations,
    run_advocate_agent,
)

__all__ = [
    "AgentStatus",
    "UrgencyLevel",
    "ActionType",
    "AdvocateRecommendation",
    "AdvocateDecisionOutput",
    "CandidateRecommendation",
    "AdvocateLLMExtractionResult",
    "AdvocateAgentResponse",
    "AdvocateDecisionInput",
    "ADVOCATE_SYSTEM_PROMPT",
    "ADVOCATE_USER_PROMPT_TEMPLATE",
    "AdvocateAgent",
    "map_risk_to_urgency",
    "calculate_net_savings",
    "format_top_3_recommendations",
    "run_advocate_agent",
]
