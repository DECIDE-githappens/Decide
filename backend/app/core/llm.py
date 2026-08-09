import os
import time
import logging
from typing import Type, TypeVar, Any, List
from pydantic import BaseModel

logger = logging.getLogger("DECIDE.LLMManager")
logger.setLevel(logging.INFO)
if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S,%f"))
    logger.addHandler(ch)

T = TypeVar('T', bound=BaseModel)

class QuotaExhaustedError(RuntimeError):
    pass

class LLMUsageTracker:
    def __init__(self):
        self.logical_calls = {"Scout": 0, "Economist": 0, "Advocate": 0, "Auditor": 0}
        self.provider_attempts = {"gemini": 0, "openai": 0, "anthropic": 0}

    def record_logical_call(self, agent_name: str):
        if agent_name in self.logical_calls:
            self.logical_calls[agent_name] += 1
        else:
            self.logical_calls[agent_name] = 1

    def record_provider_attempt(self, provider: str):
        if provider in self.provider_attempts:
            self.provider_attempts[provider] += 1
        else:
            self.provider_attempts[provider] = 1

    def print_summary(self):
        logger.info("[LLM USAGE]")
        for agent, count in self.logical_calls.items():
            logger.info(f"  {agent} logical LLM requests: {count}")
        logger.info(f"  Total logical requests: {sum(self.logical_calls.values())}")
        logger.info("[PROVIDER ATTEMPTS]")
        for provider, count in self.provider_attempts.items():
            logger.info(f"  {provider.capitalize()} attempts: {count}")

tracker = LLMUsageTracker()

class LLMManager:
    def __init__(self):
        self.provider_config = os.getenv("LLM_PROVIDER", "auto").lower()
        self.temperature = 0.0

        self.keys = {
            "gemini": os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"),
            "openai": os.getenv("OPENAI_API_KEY"),
            "anthropic": os.getenv("ANTHROPIC_API_KEY"),
        }

        self.models = {
            "gemini": os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
            "openai": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "anthropic": os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest"),
        }

    def _is_provider_availability_error(self, e: Exception) -> bool:
        """Determines if the exception warrants a fallback (429, Timeout, etc.)."""
        exc_name = type(e).__name__
        if exc_name in ["ResourceExhausted", "DeadlineExceeded", "RateLimitError", "APITimeoutError", "TimeoutError"]:
            return True
        
        # Generic HTTP 429 checks for other underlying errors
        error_msg = str(e).lower()
        if "429" in error_msg or "resource_exhausted" in error_msg or "rate limit" in error_msg or "timeout" in error_msg:
            return True
            
        return False

    def _is_quota_error(self, e: Exception) -> bool:
        """Determines if the exception is a strict quota/billing exhaustion error."""
        error_msg = str(e).lower()
        if "insufficient_quota" in error_msg or "credit_balance_exhausted" in error_msg or "billing" in error_msg:
            return True
        return False

    def generate(self, agent_name: str, system_prompt: str, user_prompt: str, response_model: Type[T]) -> T:
        tracker.record_logical_call(agent_name)
        
        providers_to_try = []
        if self.provider_config == "auto":
            # Force exact fallback order: Gemini -> Anthropic -> OpenAI
            if self.keys.get("gemini"): providers_to_try.append("gemini")
            if self.keys.get("anthropic"): providers_to_try.append("anthropic")
            if self.keys.get("openai"): providers_to_try.append("openai")
        elif self.provider_config in self.keys and self.keys[self.provider_config]:
            providers_to_try.append(self.provider_config)

        if not providers_to_try:
            raise RuntimeError("No LLM providers configured with API keys.")

        last_exception = None

        for attempt, provider in enumerate(providers_to_try, 1):
            tracker.record_provider_attempt(provider)
            model_name = self.models[provider]
            
            logger.info(f"[LLM] Agent: {agent_name}")
            logger.info(f"[LLM] Provider selected: {provider.capitalize()}")
            logger.info(f"[LLM] Model: {model_name}")
            logger.info(f"[LLM] Attempt: {attempt}")

            try:
                from langchain_core.messages import SystemMessage, HumanMessage
                llm = None
                
                if provider == "gemini":
                    try:
                        from langchain_google_genai import ChatGoogleGenerativeAI
                    except ImportError as e:
                        raise ImportError("langchain_google_genai package is required.") from e
                    llm = ChatGoogleGenerativeAI(
                        model=model_name,
                        temperature=self.temperature,
                        google_api_key=self.keys["gemini"],
                        max_retries=0
                    )
                elif provider == "openai":
                    from langchain_openai import ChatOpenAI
                    llm = ChatOpenAI(
                        model=model_name,
                        temperature=self.temperature,
                        api_key=self.keys["openai"],
                        max_retries=0
                    )
                elif provider == "anthropic":
                    from langchain_anthropic import ChatAnthropic
                    llm = ChatAnthropic(
                        model=model_name,
                        temperature=self.temperature,
                        api_key=self.keys["anthropic"],
                        max_retries=0
                    )

                if llm:
                    structured_llm = llm.with_structured_output(response_model)
                    result = structured_llm.invoke([
                        SystemMessage(content=system_prompt),
                        HumanMessage(content=user_prompt)
                    ])
                    if isinstance(result, response_model):
                        return result
                    elif isinstance(result, dict):
                        return response_model.model_validate(result)
                    
            except Exception as e:
                last_exception = e
                # Immediately mark unavailable for this run and fall back
                if self._is_provider_availability_error(e) or self._is_quota_error(e):
                    if attempt < len(providers_to_try):
                        logger.warning(f"[LLM] {provider.capitalize()} failed: {type(e).__name__} - {str(e)[:100]}")
                        logger.warning(f"[LLM] Falling back to {providers_to_try[attempt].capitalize()}")
                        continue
                    else:
                        logger.error(f"[LLM] {provider.capitalize()} failed and no more fallbacks available.")
                        if self._is_quota_error(e):
                            raise QuotaExhaustedError(f"All providers exhausted due to quota constraints. Last error: {type(last_exception).__name__} - {str(last_exception)}")
                        # If the last one was just a timeout, we check if any previous ones were quota
                        raise RuntimeError(f"All providers exhausted. Last error: {type(last_exception).__name__} - {str(last_exception)}")
                else:
                    # Generic error (e.g., validation, syntax)
                    logger.error(f"[LLM] Non-recoverable error for {provider.capitalize()}: {type(e).__name__} - {str(e)}")
                    raise e
                    
        if last_exception:
            if getattr(self, '_is_quota_error', lambda x: False)(last_exception):
                raise QuotaExhaustedError(f"LLM generation failed due to quota: {type(last_exception).__name__} - {str(last_exception)}")
            raise RuntimeError(f"LLM generation failed: {type(last_exception).__name__} - {str(last_exception)}")
        raise RuntimeError("LLM generation failed for unknown reasons.")

llm_manager = LLMManager()
