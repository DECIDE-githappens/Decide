import pytest
from unittest.mock import patch, MagicMock
from app.core.llm import llm_manager, QuotaExhaustedError
from app.agents.decide.orchestrator.state import DecideOrchestratorState
from app.agents.decide.orchestrator.graph import scout_node, economist_node, advocate_node, auditor_node
from app.agents.decide.core.models import AgentStatus

@pytest.fixture
def base_state():
    return {
        "decision_id": "DEC-TEST",
        "raw_input": "Mocked context",
        "decision_record": {},
        "metadata": {}
    }

def test_A_complete_historical_record_zero_calls(base_state):
    base_state["decision_record"] = {
        "decision_id": "DEC-TEST",
        "title": "Complete Task",
        "department": "Ops",
        "priority": "High",
        "sla_total_hours": 72,
        "elapsed_hours": 10,
        "risk_score": 5,
        "risk_level": "Medium",
        "estimated_loss": 0.0,
        "primary_root_cause": "Test",
        "recommended_action": "Mock Action",
        "fairness_flag": False,
        "audit_notes": "Valid"
    }

    with patch('app.core.llm.LLMManager.generate') as mock_gen:
        # Pass through all nodes
        s_res = scout_node(base_state)
        base_state.update(s_res)
        e_res = economist_node(base_state)
        base_state.update(e_res)
        adv_res = advocate_node(base_state)
        base_state.update(adv_res)
        aud_res = auditor_node(base_state)
        
        # 0 LLM calls should have been made
        mock_gen.assert_not_called()
        assert s_res["current_stage"] == "Completed"

def test_B_advocate_missing_only_advocate_executes(base_state):
    base_state["decision_record"] = {
        "decision_id": "DEC-TEST",
        "title": "Incomplete Task",
        "department": "Ops",
        "priority": "High",
        "sla_total_hours": 72,
        "risk_score": 5,
        "risk_level": "Medium",
        "estimated_loss": 0.0,
        "primary_root_cause": "Test",
        "dependencies": [],
        # MISSING recommended_action
        "fairness_flag": False,
        "audit_notes": "Valid"
    }


    from app.agents.decide_advocate_agent.models import AdvocateLLMExtractionResult, CandidateRecommendation
    with patch('app.core.llm.LLMManager.generate') as mock_gen:
        rec = CandidateRecommendation(
            action="Generated Action",
            action_type="Executive Override",
            confidence_score=0.95,
            reasoning="Test reasoning",
            target_owner_role="VP",
            estimated_cost_to_execute=0.0
        )
        mock_gen.return_value = AdvocateLLMExtractionResult(
            stakeholders=["VP"],
            recommendations=[rec, rec, rec],
            recommended_action="Generated Action",
            reasoning="Test reasoning"
        )
        
        s_res = scout_node(base_state)
        base_state.update(s_res)
        assert mock_gen.call_count == 0

        e_res = economist_node(base_state)
        base_state.update(e_res)
        assert mock_gen.call_count == 0

        adv_res = advocate_node(base_state)
        base_state.update(adv_res)
        assert mock_gen.call_count == 1
        assert adv_res["decision_record"]["recommended_action"] == "Generated Action"

        aud_res = auditor_node(base_state)
        assert mock_gen.call_count == 1

def test_C_same_record_persistence(base_state):
    # This simulates what happens when the record generated in Test B is fed back
    base_state["decision_record"] = {
        "decision_id": "DEC-TEST",
        "title": "Incomplete Task",
        "department": "Ops",
        "priority": "High",
        "sla_total_hours": 72,
        "risk_score": 5,
        "risk_level": "Medium",
        "estimated_loss": 0.0,
        "primary_root_cause": "Test",
        "dependencies": [],
        "recommended_action": "Generated Action", # NOW PERSISTED
        "fairness_flag": False,
        "audit_notes": "Valid"
    }
    
    with patch('app.core.llm.LLMManager.generate') as mock_gen:
        s_res = scout_node(base_state)
        base_state.update(s_res)
        e_res = economist_node(base_state)
        base_state.update(e_res)
        adv_res = advocate_node(base_state)
        base_state.update(adv_res)
        aud_res = auditor_node(base_state)
        
        # 0 NEW LLM calls
        mock_gen.assert_not_called()

def test_D_E_F_provider_fallback_quota_exhausted():
    orig_provider_config = llm_manager.provider_config
    orig_keys = llm_manager.keys.copy()

    try:
        llm_manager.provider_config = "auto"
        llm_manager.keys["gemini"] = "fake-key"
        llm_manager.keys["anthropic"] = "fake-key"
        llm_manager.keys["openai"] = "fake-key"
        
        class MockResponseModel:
            pass
            
        with patch('langchain_google_genai.ChatGoogleGenerativeAI') as mock_gemini_cls, \
             patch('langchain_anthropic.ChatAnthropic') as mock_anthropic_cls, \
             patch('langchain_openai.ChatOpenAI') as mock_openai_cls:
            
            mock_gemini = mock_gemini_cls.return_value.with_structured_output.return_value.invoke
            mock_anthropic = mock_anthropic_cls.return_value.with_structured_output.return_value.invoke
            mock_openai = mock_openai_cls.return_value.with_structured_output.return_value.invoke
            
            # Test D: Gemini fails -> Anthropic invoked
            mock_gemini.side_effect = Exception("429 ResourceExhausted Error from Gemini")
            mock_anthropic.return_value = MockResponseModel()
            
            llm_manager.generate("Test", "sys", "usr", MockResponseModel)
            assert mock_gemini.call_count == 1
            assert mock_anthropic.call_count == 1
            assert mock_openai.call_count == 0
            
            # Reset mocks
            mock_gemini.reset_mock()
            mock_anthropic.reset_mock()
            mock_openai.reset_mock()
            
            # Test E: Gemini & Anthropic fail -> OpenAI invoked
            mock_gemini.side_effect = Exception("429 RateLimit")
            mock_anthropic.side_effect = Exception("429 RateLimit")
            mock_openai.return_value = MockResponseModel()
            
            llm_manager.generate("Test", "sys", "usr", MockResponseModel)
            assert mock_gemini.call_count == 1
            assert mock_anthropic.call_count == 1
            assert mock_openai.call_count == 1
            
            # Reset mocks
            mock_gemini.reset_mock()
            mock_anthropic.reset_mock()
            mock_openai.reset_mock()
            
            # Test F: All quota exhausted -> QuotaExhaustedError
            mock_gemini.side_effect = Exception("insufficient_quota")
            mock_anthropic.side_effect = Exception("credit_balance_exhausted")
            mock_openai.side_effect = Exception("billing error")
            
            with pytest.raises(QuotaExhaustedError) as exc_info:
                llm_manager.generate("Test", "sys", "usr", MockResponseModel)
                
            assert mock_gemini.call_count == 1
            assert mock_anthropic.call_count == 1
            assert mock_openai.call_count == 1
            assert "billing" in str(exc_info.value) or "credit" in str(exc_info.value) or "quota" in str(exc_info.value)
            
    finally:
        llm_manager.provider_config = orig_provider_config
        llm_manager.keys = orig_keys
