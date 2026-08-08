"""
DECIDE Multi-Agent Governance System - Agent 4: The Auditor
============================================================
The terminal pre-execution governance gate, compliance validator, and bias auditor.
Adheres strictly to the DECIDE API Contract v2 specification.
"""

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
    from decide_auditor_agent.security import (
        validate_anonymization,
        mask_pii,
        setup_auditor_logger,
    )
    from decide_auditor_agent.agent import (
        AuditorAgent,
        run_auditor_agent,
        detect_disparate_impact,
        parse_priority_score,
    )
except ImportError:
    from decide.agents.auditor.models import (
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
    from decide.agents.auditor.security import (
        validate_anonymization,
        mask_pii,
        setup_auditor_logger,
    )
    from decide.agents.auditor.agent import (
        AuditorAgent,
        run_auditor_agent,
        detect_disparate_impact,
        parse_priority_score,
    )

__all__ = [
    "AuditorAgent",
    "run_auditor_agent",
    "detect_disparate_impact",
    "parse_priority_score",
    "BiasCategory",
    "SeverityLevel",
    "AgentStatus",
    "AuditVerdict",
    "ComplianceViolation",
    "BiasAssessment",
    "HumanOverrideRecord",
    "DepartmentMetric",
    "GovernanceReport",
    "AuditorDecisionOutput",
    "AuditorLLMExtractionResult",
    "AuditorAgentResponse",
    "AuditorDecisionInput",
    "validate_anonymization",
    "mask_pii",
    "setup_auditor_logger",
]
