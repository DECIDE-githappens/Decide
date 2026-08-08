"""
DECIDE Multi-Agent Governance System - Economist Agent Security & PII Protection
=================================================================================
Utilities for scrubbing personally identifiable information (PII), 
credential redaction, and audit logging compliance for the Economist Agent.
"""

import re
import logging
from typing import Optional

# Regex patterns for standard PII entities
EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
PHONE_PATTERN = re.compile(r'(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{3,4}|\+?[1-9]\d{6,14}')
SSN_PATTERN = re.compile(r'\b\d{3}-\d{2}-\d{4}\b')
CREDIT_CARD_PATTERN = re.compile(r'\b(?:\d{4}[-\s]?){3}\d{4}\b')
BEARER_TOKEN_PATTERN = re.compile(r'(Bearer\s+)[A-Za-z0-9\-._~+/]+=*', re.IGNORECASE)
API_KEY_PATTERN = re.compile(r'(api[_-]?key[\s:=]+)[\'"]?([A-Za-z0-9_\-]{16,})[\'"]?', re.IGNORECASE)


def mask_pii(text: Optional[str]) -> str:
    """
    Scrub high-risk Personally Identifiable Information (PII) and secret credentials 
    from logs and agent reasoning traces.
    """
    if not text:
        return ""
    
    sanitized = text
    # Mask API keys and Bearer tokens first
    sanitized = API_KEY_PATTERN.sub(r'\1[REDACTED_API_KEY]', sanitized)
    sanitized = BEARER_TOKEN_PATTERN.sub(r'\1[REDACTED_TOKEN]', sanitized)
    
    # Mask Financial / Government IDs
    sanitized = CREDIT_CARD_PATTERN.sub(r'[REDACTED_CARD_NUMBER]', sanitized)
    sanitized = SSN_PATTERN.sub(r'[REDACTED_SSN]', sanitized)
    
    # Mask Communication coordinates
    sanitized = EMAIL_PATTERN.sub(r'[REDACTED_EMAIL]', sanitized)
    sanitized = PHONE_PATTERN.sub(r'[REDACTED_PHONE]', sanitized)
    
    return sanitized


class PIIScrubbingFormatter(logging.Formatter):
    """Logging Formatter that automatically masks PII in all emitted log messages."""
    
    def format(self, record: logging.LogRecord) -> str:
        original_msg = super().format(record)
        return mask_pii(original_msg)


def setup_economist_logger(name: str = "DECIDE.EconomistAgent", level: int = logging.INFO) -> logging.Logger:
    """
    Configures a production-grade, security-hardened logger with PII sanitization.
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Avoid duplicate handlers if already initialized
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = PIIScrubbingFormatter(
            fmt="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = False
        
    return logger
