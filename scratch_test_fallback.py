import sys
import os
import json
from unittest.mock import patch, MagicMock

# Add backend dir to sys.path
sys.path.append(r"C:\Users\Aashikaa\Desktop\Decide\backend")
from app.core.llm import LLMManager, tracker
from pydantic import BaseModel

class DummyResponse(BaseModel):
    success: bool
    msg: str

def test_fallback():
    manager = LLMManager()
    manager.provider_config = "auto"
    manager.keys = {"gemini": "mock_gemini", "openai": "mock_openai", "anthropic": "mock_anthropic"}
    
    # 1. Gemini -> 429, OpenAI -> Success
    class MockResourceExhausted(Exception):
        pass

    def mock_invoke_gemini(*args, **kwargs):
        raise MockResourceExhausted("429 RESOURCE_EXHAUSTED")
        
    def mock_invoke_openai(*args, **kwargs):
        return DummyResponse(success=True, msg="Hello from OpenAI")

    print("\n--- TEST 1: Gemini 429 -> OpenAI Success ---")
    with patch.dict('sys.modules', {
             'langchain_google_genai': MagicMock(),
             'langchain_openai': MagicMock(),
             'langchain_anthropic': MagicMock()
         }), \
         patch("langchain_google_genai.ChatGoogleGenerativeAI") as mock_gemini_cls, \
         patch("langchain_openai.ChatOpenAI") as mock_openai_cls:
         
         mock_gemini_inst = MagicMock()
         mock_gemini_inst.with_structured_output.return_value.invoke.side_effect = mock_invoke_gemini
         mock_gemini_cls.return_value = mock_gemini_inst
         
         mock_openai_inst = MagicMock()
         mock_openai_inst.with_structured_output.return_value.invoke.side_effect = mock_invoke_openai
         mock_openai_cls.return_value = mock_openai_inst
         
         result = manager.generate("QA_Agent", "System", "User", DummyResponse)
         print(f"Result: {result}")
         
    tracker.print_summary()
    
    # Reset tracker
    tracker.logical_calls.clear()
    tracker.provider_attempts.clear()
    
    # 2. Gemini -> 429, OpenAI -> 429, Anthropic -> Success
    def mock_invoke_anthropic(*args, **kwargs):
        return DummyResponse(success=True, msg="Hello from Anthropic")
        
    print("\n--- TEST 2: Gemini 429 -> OpenAI 429 -> Anthropic Success ---")
    with patch.dict('sys.modules', {
             'langchain_google_genai': MagicMock(),
             'langchain_openai': MagicMock(),
             'langchain_anthropic': MagicMock()
         }), \
         patch("langchain_google_genai.ChatGoogleGenerativeAI") as mock_gemini_cls, \
         patch("langchain_openai.ChatOpenAI") as mock_openai_cls, \
         patch("langchain_anthropic.ChatAnthropic") as mock_anthropic_cls:
         
         mock_gemini_inst = MagicMock()
         mock_gemini_inst.with_structured_output.return_value.invoke.side_effect = mock_invoke_gemini
         mock_gemini_cls.return_value = mock_gemini_inst
         
         mock_openai_inst = MagicMock()
         mock_openai_inst.with_structured_output.return_value.invoke.side_effect = mock_invoke_gemini # reuse 429
         mock_openai_cls.return_value = mock_openai_inst
         
         mock_anthropic_inst = MagicMock()
         mock_anthropic_inst.with_structured_output.return_value.invoke.side_effect = mock_invoke_anthropic
         mock_anthropic_cls.return_value = mock_anthropic_inst
         
         result = manager.generate("QA_Agent", "System", "User", DummyResponse)
         print(f"Result: {result}")
         
    tracker.print_summary()
    
    # Reset tracker
    tracker.logical_calls.clear()
    tracker.provider_attempts.clear()

    # 3. Gemini -> 429, OpenAI -> 429, Anthropic -> 429
    print("\n--- TEST 3: All fail ---")
    with patch.dict('sys.modules', {
             'langchain_google_genai': MagicMock(),
             'langchain_openai': MagicMock(),
             'langchain_anthropic': MagicMock()
         }), \
         patch("langchain_google_genai.ChatGoogleGenerativeAI") as mock_gemini_cls, \
         patch("langchain_openai.ChatOpenAI") as mock_openai_cls, \
         patch("langchain_anthropic.ChatAnthropic") as mock_anthropic_cls:
         
         mock_gemini_inst = MagicMock()
         mock_gemini_inst.with_structured_output.return_value.invoke.side_effect = mock_invoke_gemini
         mock_gemini_cls.return_value = mock_gemini_inst
         
         mock_openai_inst = MagicMock()
         mock_openai_inst.with_structured_output.return_value.invoke.side_effect = mock_invoke_gemini # reuse 429
         mock_openai_cls.return_value = mock_openai_inst
         
         mock_anthropic_inst = MagicMock()
         mock_anthropic_inst.with_structured_output.return_value.invoke.side_effect = mock_invoke_gemini # reuse 429
         mock_anthropic_cls.return_value = mock_anthropic_inst
         
         try:
             result = manager.generate("QA_Agent", "System", "User", DummyResponse)
             print(f"Result: {result}")
         except Exception as e:
             print(f"Caught Expected Exception: {type(e).__name__} - {e}")
             
    tracker.print_summary()

if __name__ == '__main__':
    test_fallback()
