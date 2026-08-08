"""
DECIDE Multi-Agent Governance System - Auditor Agent Test Suite
================================================================
Comprehensive test suite verifying deterministic Disparate Impact math,
zero-division error resilience, PII security gate validation, upstream envelope extraction,
LLM fallback to LOW_CONFIDENCE, markdown JSON parsing, invalid JSON error handling,
and strict DECIDE API Contract v2 compliance.
"""

import sys
import os
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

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
    )
    from decide_auditor_agent.agent import (
        AuditorAgent,
        run_auditor_agent,
        detect_disparate_impact,
        parse_priority_score,
        safe_float,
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
    from security import (
        validate_anonymization,
        mask_pii,
    )
    from agent import (
        AuditorAgent,
        run_auditor_agent,
        detect_disparate_impact,
        parse_priority_score,
        safe_float,
    )


class TestDisparateImpactMath(unittest.TestCase):
    """Test suite for deterministic Disparate Impact (80% rule) calculations and math safety."""

    def test_disparate_impact_detection_below_threshold(self):
        """Verify that a department with DI < 0.80 is flagged for DEPARTMENT_BIAS."""
        decisions = [
            # Finance (high priority decisions)
            {"department": "Finance", "priority": "Critical", "projected_loss_7_days": 50000.0},
            {"department": "Finance", "priority": "Critical", "projected_loss_7_days": 40000.0},
            {"department": "Finance", "priority": "High", "projected_loss_7_days": 30000.0},
            # HR (deprioritized / low priority decisions)
            {"department": "HR", "priority": "Low", "projected_loss_7_days": 5000.0},
            {"department": "HR", "priority": "Low", "projected_loss_7_days": 6000.0},
        ]
        # Population mean: (4+4+3 + 1+1) / 5 = 13 / 5 = 2.6
        # Finance mean: (4+4+3)/3 = 3.667 -> DI = 3.667 / 2.6 = 1.41
        # HR mean: (1+1)/2 = 1.0 -> DI = 1.0 / 2.6 = 0.3846 (< 0.80 benchmark)
        dept_metrics, verdict, anomalies = detect_disparate_impact(decisions, threshold=0.80)

        self.assertEqual(verdict, "DISPARATE_IMPACT_DETECTED")
        self.assertTrue(len(anomalies) > 0)
        self.assertIn("DEPARTMENT_BIAS detected in 'HR'", anomalies[0])

        hr_metric = next(m for m in dept_metrics if m.department == "HR")
        self.assertTrue(hr_metric.bias_flagged)
        self.assertLess(hr_metric.disparate_impact_ratio, 0.80)

        fin_metric = next(m for m in dept_metrics if m.department == "Finance")
        self.assertFalse(fin_metric.bias_flagged)
        self.assertGreater(fin_metric.disparate_impact_ratio, 0.80)

    def test_disparate_impact_balanced_dataset(self):
        """Verify that a balanced dataset reports FAIRNESS_COMPLIANT."""
        decisions = [
            {"department": "Finance", "priority": "High", "projected_loss_7_days": 20000.0},
            {"department": "Finance", "priority": "Medium", "projected_loss_7_days": 15000.0},
            {"department": "Operations", "priority": "High", "projected_loss_7_days": 22000.0},
            {"department": "Operations", "priority": "Medium", "projected_loss_7_days": 18000.0},
        ]
        dept_metrics, verdict, anomalies = detect_disparate_impact(decisions)
        self.assertEqual(verdict, "FAIRNESS_COMPLIANT")
        self.assertEqual(len(anomalies), 0)
        for m in dept_metrics:
            self.assertFalse(m.bias_flagged)
            self.assertAlmostEqual(m.disparate_impact_ratio, 1.0, places=2)

    def test_zero_division_guard_empty_dataset(self):
        """Verify that an empty decisions list does not cause ZeroDivisionError."""
        dept_metrics, verdict, anomalies = detect_disparate_impact([])
        self.assertEqual(dept_metrics, [])
        self.assertEqual(verdict, "FAIRNESS_COMPLIANT")
        self.assertEqual(anomalies, [])

    def test_zero_division_guard_zero_priority_scores(self):
        """Verify that all-zero priority scores do not cause ZeroDivisionError."""
        decisions = [
            {"department": "Legal", "priority": 0.0, "projected_loss_7_days": 0.0},
            {"department": "Legal", "priority": 0.0, "projected_loss_7_days": 0.0},
        ]
        dept_metrics, verdict, anomalies = detect_disparate_impact(decisions)
        self.assertEqual(verdict, "FAIRNESS_COMPLIANT")
        self.assertEqual(len(dept_metrics), 1)
        self.assertEqual(dept_metrics[0].disparate_impact_ratio, 1.0)

    def test_disparate_impact_with_currency_strings_and_na(self):
        """Verify that currency strings like '$50,000' and 'N/A' do not crash detect_disparate_impact."""
        decisions = [
            {"department": "Finance", "priority": "High", "projected_loss_7_days": "$50,000"},
            {"department": "Finance", "priority": "High", "projected_loss_7_days": "N/A"},
            {"department": "Finance", "priority": "Medium", "projected_loss_7_days": "$12,500.50"},
        ]
        dept_metrics, verdict, anomalies = detect_disparate_impact(decisions)
        self.assertEqual(len(dept_metrics), 1)
        self.assertEqual(dept_metrics[0].department, "Finance")
        self.assertAlmostEqual(dept_metrics[0].mean_projected_loss_7_days, 62500.50 / 3.0, places=2)

    def test_safe_float_utility(self):
        """Verify safe_float parsing of strings, currency symbols, commas, and invalid values."""
        self.assertEqual(safe_float("$1,000,000"), 1000000.0)
        self.assertEqual(safe_float("$45.50"), 45.50)
        self.assertEqual(safe_float("N/A", default=0.0), 0.0)
        self.assertEqual(safe_float(None, default=5.0), 5.0)
        self.assertEqual(safe_float(42.5), 42.5)


class TestSecurityAnonymizationGate(unittest.TestCase):
    """Test suite for unmasked PII scanning and security redaction validation."""

    def test_detect_unmasked_credit_card(self):
        payload = {"title": "Payment issue with card 4532-0123-4567-8901 in transaction"}
        is_clean, violations = validate_anonymization(payload)
        self.assertFalse(is_clean)
        self.assertTrue(any("Credit Card" in v for v in violations))

    def test_detect_unmasked_amex_credit_card(self):
        """Verify that 15-digit American Express cards (3782-822463-10005) are flagged."""
        payload = {"title": "Vendor invoice paid with Amex 3782-822463-10005"}
        is_clean, violations = validate_anonymization(payload)
        self.assertFalse(is_clean)
        self.assertTrue(any("Credit Card" in v for v in violations))

    def test_detect_unmasked_ssn(self):
        payload = {"notes": "Employee SSN: 012-34-5678 pending background check"}
        is_clean, violations = validate_anonymization(payload)
        self.assertFalse(is_clean)
        self.assertTrue(any("SSN" in v for v in violations))

    def test_detect_unmasked_email(self):
        payload = {"sender": "cfo.private@acmecorp.com", "content": "Please approve transfer"}
        is_clean, violations = validate_anonymization(payload)
        self.assertFalse(is_clean)
        self.assertTrue(any("Email" in v for v in violations))

    def test_detect_unmasked_phone_number(self):
        payload = {"caller": "+1-800-555-0199", "notes": "Customer called from 415-555-2671"}
        is_clean, violations = validate_anonymization(payload)
        self.assertFalse(is_clean)
        self.assertTrue(any("Phone number" in v for v in violations))

    def test_detect_unmasked_bearer_token(self):
        payload = {"auth": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.t-IDcSemACt8x4iTMCda8Yhe3iZaWbvV5XKSTbuAn0M", "title": "API request"}
        is_clean, violations = validate_anonymization(payload)
        self.assertFalse(is_clean)
        self.assertTrue(any("Bearer Token" in v for v in violations))

    def test_cannot_bypass_secret_check_with_redacted_substring(self):
        """Attacker trying to bypass scanner by placing [REDACTED_API_KEY] or [REDACTED_TOKEN] in payload alongside real secrets."""
        payload = {
            "api_config": "api_key=sk-live-secret-abcdef1234567890 but has [REDACTED_API_KEY] in comment",
            "auth_header": "Bearer valid_secret_token_12345 with [REDACTED_TOKEN] in log"
        }
        is_clean, violations = validate_anonymization(payload)
        self.assertFalse(is_clean)
        self.assertTrue(any("API Key" in v for v in violations))
        self.assertTrue(any("Bearer Token" in v for v in violations))

    def test_masked_payload_passes_validation(self):
        payload = {
            "title": "Payment inquiry [REDACTED_CARD_NUMBER]",
            "sender": "[REDACTED_EMAIL]",
            "notes": "Verified identity via [REDACTED_SSN]"
        }
        is_clean, violations = validate_anonymization(payload)
        self.assertTrue(is_clean)
        self.assertEqual(violations, [])

    def test_pii_masking_utility(self):
        raw = "Contact alice@example.com, SSN 987-65-4321, key api_key=sk-proj-abcdef1234567890"
        masked = mask_pii(raw)
        self.assertNotIn("alice@example.com", masked)
        self.assertNotIn("987-65-4321", masked)
        self.assertIn("[REDACTED_EMAIL]", masked)
        self.assertIn("[REDACTED_SSN]", masked)
        self.assertIn("[REDACTED_API_KEY]", masked)

    def test_non_string_types_in_validate_anonymization(self):
        """Verify that ints, floats, booleans, and None do not cause TypeError in regex checks."""
        payload = {
            "count": 42,
            "ratio": 3.14159,
            "is_active": True,
            "optional_field": None,
            "nested_list": [100, 200, False, None, {"score": 9.5}],
            "title": "Clean payload without PII"
        }
        is_clean, violations = validate_anonymization(payload)
        self.assertTrue(is_clean)
        self.assertEqual(violations, [])

        # Direct non-string arguments
        self.assertTrue(validate_anonymization(12345)[0])
        self.assertTrue(validate_anonymization(None)[0])
        self.assertTrue(validate_anonymization(True)[0])


class TestAuditorRealTimeExecution(unittest.TestCase):
    """Test suite for AuditorAgent real-time evaluation mode."""

    def test_unmasked_pii_rejection_routing(self):
        """Verify that unmasked PII causes immediate REJECTED verdict with ANOMALY_DETECTED status."""
        agent = AuditorAgent()
        dirty_payload = {
            "decision_id": "DEC-PII-01",
            "title": "Urgent wire transfer approval",
            "department": "Finance",
            "raw_content": "Wire $500k to account 1234567890 for customer SSN 123-45-6789",
            "risk_score": 7.5,
            "projected_loss_7_days": 50000.0,
        }
        response = agent.evaluate_decision(dirty_payload)

        self.assertEqual(response.status, AgentStatus.ANOMALY_DETECTED)
        self.assertEqual(response.data.final_verdict, AuditVerdict.REJECTED)
        self.assertTrue(len(response.data.compliance_flags) > 0)
        self.assertEqual(response.data.compliance_flags[0].violation_type, "UNMASKED_PII_VIOLATION")
        self.assertEqual(response.data.compliance_flags[0].severity, SeverityLevel.CRITICAL)

    def test_safe_input_normalization_and_envelope_extraction(self):
        """Verify that polymorphic inputs, None values, and nested envelopes extract safely."""
        agent = AuditorAgent()

        # Upstream combined mock structure
        input_envelope = {
            "decision_id": "DEC-NORM-01",
            "output": {
                "department": "IT",
                "vendor": "CloudCorp",
                "risk_score": None,  # Explicit None
                "estimated_loss": None,  # Explicit None
                "top_3_recommendations": [
                    {"action": "Deploy cloud hotfix immediately", "target_owner_role": "VP of Infra"}
                ]
            }
        }
        normalized = agent._normalize_input(input_envelope)

        self.assertEqual(normalized.decision_id, "DEC-NORM-01")
        self.assertEqual(normalized.department, "IT")
        self.assertEqual(normalized.vendor, "CloudCorp")
        self.assertEqual(normalized.risk_score, 5.0)  # Safe default
        self.assertEqual(normalized.projected_loss_7_days, 0.0)  # Safe default
        self.assertEqual(normalized.recommended_action, "Deploy cloud hotfix immediately")

    def test_llm_structured_success_approved(self):
        """Verify successful LLM extraction resulting in APPROVED verdict."""
        agent = AuditorAgent()

        def mock_llm_call(prompt: str):
            return AuditorLLMExtractionResult(
                final_verdict=AuditVerdict.APPROVED,
                compliance_flags=[],
                bias_detected=False,
                bias_category=BiasCategory.NONE,
                bias_explanation="All recommendations are standard and compliant with delegation matrix.",
                audit_rationale="Interim proxy sign-off satisfies business continuity policy without control bypass.",
                confidence=95
            )

        agent._call_llm = MagicMock(side_effect=mock_llm_call)

        payload = {
            "decision_id": "DEC-APP-01",
            "title": "Cloud reservation approval [REDACTED_TOKEN]",
            "department": "Engineering",
            "risk_score": 8.0,
            "projected_loss_7_days": 45000.0,
            "recommended_action": "Authorize Interim Executive Proxy Signoff",
        }

        response = agent.evaluate_decision(payload)
        self.assertEqual(response.status, AgentStatus.SUCCESS)
        self.assertEqual(response.confidence, 95)
        self.assertEqual(response.data.final_verdict, AuditVerdict.APPROVED)
        self.assertEqual(response.data.compliance_flags, [])
        self.assertFalse(response.data.bias_check.bias_detected)

    def test_llm_markdown_json_parsing(self):
        """Mock the LLM to return a valid JSON string wrapped in Markdown (```json ... ```) with conversational filler and verify evaluate_decision parses successfully with status=SUCCESS."""
        agent = AuditorAgent()

        mock_markdown_response = """Here is the audit response:
```json
{
  "final_verdict": "APPROVED",
  "compliance_flags": [],
  "bias_detected": false,
  "bias_category": "NONE",
  "bias_explanation": "Fairness check passed without anomalies.",
  "audit_rationale": "Markdown formatting stripped successfully and parsed without error.",
  "confidence": 94
}
```
Let me know if you need anything else."""
        agent._call_llm = MagicMock(return_value=mock_markdown_response)

        payload = {
            "decision_id": "DEC-MD-01",
            "title": "Cloud upgrade",
            "department": "Engineering",
            "risk_score": 4.0,
            "projected_loss_7_days": 10000.0,
            "recommended_action": "Execute standard capacity upgrade",
        }

        response = agent.evaluate_decision(payload)
        self.assertEqual(response.status, AgentStatus.SUCCESS)
        self.assertEqual(response.confidence, 94)
        self.assertEqual(response.data.final_verdict, AuditVerdict.APPROVED)
        self.assertEqual(response.data.audit_rationale, "Markdown formatting stripped successfully and parsed without error.")
        self.assertFalse(response.data.bias_check.bias_detected)

    def test_curly_braces_in_top_3_summary_escaping(self):
        """Verify that curly braces in department, vendor, primary_root_cause, title, content, and top_3_recommendations do not cause KeyError in prompt format."""
        agent = AuditorAgent()
        agent._call_llm = MagicMock(return_value=AuditorLLMExtractionResult(
            final_verdict=AuditVerdict.APPROVED,
            compliance_flags=[],
            bias_detected=False,
            bias_category=BiasCategory.NONE,
            bias_explanation="Valid prompt formatting.",
            audit_rationale="Successfully escaped JSON curly braces.",
            confidence=95
        ))

        payload = {
            "decision_id": "DEC-BRACE-01",
            "title": "Config fix with {special_key: 'value'}",
            "department": "Engineering {Core}",
            "vendor": "CloudVendor {AWS}",
            "primary_root_cause": "Process - {Indecision}",
            "business_unit": "Digital {Platform}",
            "raw_content": "Logs indicate {\"err\": 500, \"status\": \"FAILED\"}",
            "risk_score": 4.5,
            "projected_loss_7_days": 10000.0,
            "top_3_recommendations": [
                {"action": "Apply patch {\"fix\": true, \"build\": 104}", "target_owner_role": "DevOps {Lead}"}
            ]
        }

        response = agent.evaluate_decision(payload)
        self.assertEqual(response.status, AgentStatus.SUCCESS)
        self.assertEqual(response.data.final_verdict, AuditVerdict.APPROVED)

    def test_process_record_sanitizes_all_dynamic_string_inputs(self):
        """Verify that process_record sanitizes all dynamic string variables containing curly braces to prevent KeyError."""
        agent = AuditorAgent()
        captured_prompts = []

        def mock_llm(prompt: str):
            captured_prompts.append(prompt)
            return AuditorLLMExtractionResult(
                final_verdict=AuditVerdict.APPROVED,
                compliance_flags=[],
                bias_detected=False,
                bias_category=BiasCategory.NONE,
                bias_explanation="All braces sanitized cleanly.",
                audit_rationale="Execution valid.",
                confidence=98
            )

        agent._call_llm = MagicMock(side_effect=mock_llm)

        payload = {
            "decision_id": "DEC-{BRACED_ID}",
            "title": "Title with {braced_key}",
            "department": "Department {Dept_Key}",
            "decision_type": "DecisionType {Type_Key}",
            "business_unit": "BusinessUnit {BU_Key}",
            "priority": "Priority {Prio_Key}",
            "vendor": "Vendor {Vendor_Key}",
            "current_owner": "Owner {Owner_Key}",
            "raw_content": "Raw content with {\"json_key\": \"value\", \"nested\": {\"k\": 1}}",
            "primary_root_cause": "Root cause {Cause_Key}",
            "recommended_action": "Action {Action_Key}",
            "risk_score": 6.5,
            "projected_loss_7_days": 25000.0,
            "top_3_recommendations": [
                {"action": "Action 1 with {act_1}", "target_owner_role": "Role {role_1}"},
                {"action": "Action 2 with {act_2}", "target_owner_role": "Role {role_2}"}
            ]
        }

        # Direct call to process_record
        response = agent.process_record(payload)
        self.assertEqual(response.status, AgentStatus.SUCCESS)
        self.assertEqual(response.confidence, 98)
        self.assertEqual(len(captured_prompts), 1)
        self.assertIn("Title: Title with {{braced_key}}", captured_prompts[0])
        self.assertIn("Department: Department {{Dept_Key}}", captured_prompts[0])
        self.assertIn("Recommended Primary Action: Action {{Action_Key}}", captured_prompts[0])
        self.assertIn("Decision ID: DEC-{{BRACED_ID}}", captured_prompts[0])
        self.assertIn("- [Role {{role_1}}] Action 1 with {{act_1}}", captured_prompts[0])

    def test_llm_garbage_json_fallback(self):
        """Mock the LLM to return completely invalid JSON and verify evaluate_decision catches the error with status=LOW_CONFIDENCE and confidence=0."""
        agent = AuditorAgent()
        agent._call_llm = MagicMock(return_value="This is just plain text.")

        payload = {
            "decision_id": "DEC-GARBAGE-JSON-01",
            "title": "Vendor renegotiation",
            "department": "Procurement",
            "risk_score": 5.0,
            "projected_loss_7_days": 15000.0,
            "recommended_action": "Renegotiate vendor terms",
        }

        response = agent.evaluate_decision(payload)
        self.assertEqual(response.status, AgentStatus.LOW_CONFIDENCE)
        self.assertEqual(response.confidence, 0)
        self.assertEqual(response.data.final_verdict, AuditVerdict.APPROVED)
        self.assertIn("JSONDecodeError", response.reasoning)

    def test_llm_fallback_low_confidence_escalation(self):
        """Verify that when LLM fails, the agent falls back to LOW_CONFIDENCE and human review."""
        agent = AuditorAgent()

        # Simulate LLM crash
        agent._call_llm = MagicMock(side_effect=RuntimeError("OpenAI API unreachable"))

        payload = {
            "decision_id": "DEC-FALLBACK-01",
            "title": "Emergency database override",
            "department": "IT",
            "risk_score": 8.5,  # High risk trigger
            "projected_loss_7_days": 80000.0,
            "recommended_action": "Emergency policy bypass and database hotpatch",
        }

        response = agent.evaluate_decision(payload)
        self.assertEqual(response.status, AgentStatus.LOW_CONFIDENCE)
        self.assertEqual(response.confidence, 0)
        self.assertEqual(response.data.final_verdict, AuditVerdict.ESCALATED_TO_HUMAN)
        self.assertTrue(len(response.data.compliance_flags) > 0)
        self.assertEqual(response.data.compliance_flags[0].violation_type, "ELEVATED_RISK_POLICY_REVIEW")

    def test_contract_v2_json_serialization(self):
        """Verify strict DECIDE API Contract v2 serialization."""
        agent = AuditorAgent()

        def mock_llm_call(prompt: str):
            return AuditorLLMExtractionResult(
                final_verdict=AuditVerdict.APPROVED,
                compliance_flags=[],
                bias_detected=False,
                bias_category=BiasCategory.NONE,
                bias_explanation="No bias detected.",
                audit_rationale="Approved without reservations.",
                confidence=90
            )

        agent._call_llm = MagicMock(side_effect=mock_llm_call)

        payload = {
            "decision_id": "DEC-SER-01",
            "title": "Vendor contract extension",
            "department": "Procurement",
            "risk_score": 4.5,
            "projected_loss_7_days": 12000.0,
            "recommended_action": "Extend contract terms by 30 days",
        }

        serialized = run_auditor_agent(payload, agent_instance=agent)

        self.assertEqual(serialized["decision_id"], "DEC-SER-01")
        self.assertEqual(serialized["agent"], "Auditor")
        self.assertEqual(serialized["status"], "SUCCESS")
        self.assertEqual(serialized["confidence"], 90)
        self.assertIn("timestamp", serialized)
        self.assertEqual(serialized["data"]["final_verdict"], "APPROVED")


class TestAuditorBatchExecution(unittest.TestCase):
    """Test suite for AuditorAgent batch governance and override analysis mode."""

    def test_batch_audit_with_human_overrides(self):
        agent = AuditorAgent()

        decisions = [
            {"department": "Marketing", "priority": "Critical", "projected_loss_7_days": 40000.0},
            {"department": "Marketing", "priority": "High", "projected_loss_7_days": 35000.0},
            {"department": "Engineering", "priority": "Low", "projected_loss_7_days": 5000.0},
            {"department": "Engineering", "priority": "Low", "projected_loss_7_days": 4000.0},
        ]

        overrides = [
            HumanOverrideRecord(
                override_id="OVR-01",
                decision_id="DEC-101",
                timestamp=datetime.now(timezone.utc),
                target_agent="Advocate",
                user_action="REJECTED_RECOMMENDATION",
                department_id="Engineering"
            ),
            HumanOverrideRecord(
                override_id="OVR-02",
                decision_id="DEC-102",
                timestamp=datetime.now(timezone.utc),
                target_agent="Economist",
                user_action="MANUAL_PRIORITY_INCREASE",
                department_id="Marketing"
            ),
        ]

        report = agent.audit_batch(decisions, overrides)

        self.assertIsInstance(report, GovernanceReport)
        self.assertEqual(report.total_decisions_audited, 4)
        self.assertEqual(report.total_overrides_analyzed, 2)
        self.assertEqual(len(report.department_metrics), 2)
        self.assertEqual(report.fairness_verdict, "DISPARATE_IMPACT_DETECTED")
        self.assertTrue(len(report.flagged_anomalies) > 0)
        self.assertTrue(len(report.recommendations) > 0)

    def test_batch_audit_with_polymorphic_overrides_dict_and_models(self):
        """Verify that overrides containing dicts, objects, and strings do not raise AttributeError."""
        agent = AuditorAgent()

        decisions = [
            {"department": "Finance", "priority": "High", "projected_loss_7_days": 10000.0}
        ]

        overrides = [
            HumanOverrideRecord(
                override_id="OVR-01",
                decision_id="DEC-101",
                timestamp=datetime.now(timezone.utc),
                target_agent="Advocate",
                user_action="REJECTED_RECOMMENDATION",
                department_id="Finance"
            ),
            {"department_id": "Engineering", "user_action": "MANUAL_RECOVERY"},
            {"department": "Cloud Ops", "user_action": "TIMEOUT_BYPASS"},
            "invalid_non_dict_override_entry"
        ]

        report = agent.audit_batch(decisions, overrides)
        self.assertEqual(report.total_overrides_analyzed, 4)
        self.assertEqual(report.total_decisions_audited, 1)

    def test_detect_disparate_impact_with_none_and_falsy_items(self):
        """Verify that None, falsy, or non-dict items in decisions list are skipped cleanly."""
        decisions = [
            None,
            {},
            "invalid_string_entry",
            {"department": "Operations", "priority": "High", "projected_loss_7_days": 10000.0},
            None,
        ]
        dept_metrics, verdict, anomalies = detect_disparate_impact(decisions)
        self.assertEqual(verdict, "FAIRNESS_COMPLIANT")
        self.assertEqual(len(dept_metrics), 1)
        self.assertEqual(dept_metrics[0].department, "Operations")


class TestAuditorProviders(unittest.TestCase):
    """Test suite for LLM provider configuration and error handling."""

    def test_gemini_provider_default_model(self):
        agent = AuditorAgent(provider="gemini")
        self.assertEqual(agent.model_name, "gemini-1.5-pro")
        self.assertEqual(agent.provider, "gemini")

    def test_gemini_provider_missing_api_key_raises_error(self):
        mock_core = MagicMock()
        with patch.dict(sys.modules, {"langchain_core": mock_core, "langchain_core.messages": mock_core}):
            with patch.dict(os.environ, {}, clear=True):
                agent = AuditorAgent(provider="gemini")
                with self.assertRaises(RuntimeError) as ctx:
                    agent._call_llm("test prompt")
                self.assertIn("Google/Gemini API key is required", str(ctx.exception))

    def test_gemini_provider_missing_package_raises_import_error(self):
        mock_core = MagicMock()
        with patch.dict(sys.modules, {"langchain_core": mock_core, "langchain_core.messages": mock_core, "langchain_google_genai": None}):
            agent = AuditorAgent(provider="gemini", api_key="test-gemini-key")
            with self.assertRaises(RuntimeError) as ctx:
                agent._call_llm("test prompt")
            self.assertIn("The 'langchain_google_genai' package is required", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

