"""
DECIDE Multi-Agent Governance System - Auditor Agent Security & PII Protection
================================================================================
Comprehensive PII validation, secret credential redaction, and compliance scanning
for the Auditor Agent. Ensures zero raw sensitive data breaches pre-execution gates.
"""

import re
import logging
from typing import Optional, Union, Dict, Any, List, Tuple

# Strict regex patterns for detecting unmasked sensitive entities
EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
PHONE_PATTERN = re.compile(r'(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{3,4}|\+?[1-9]\d{6,14}')
SSN_PATTERN = re.compile(r'\b\d{3}-\d{2}-\d{4}\b|\bSSN\s*[:=]\s*\d{9}\b', re.IGNORECASE)
CREDIT_CARD_PATTERN = re.compile(r'\b(?:\d[-\s]?){13,16}\b')
BANK_ACCOUNT_PATTERN = re.compile(r'\b(?:routing|account)[\s_#:-]*\d{8,17}\b|\bIBAN\s*[A-Z]{2}\d{2}[A-Z0-9]{12,30}\b', re.IGNORECASE)
BEARER_TOKEN_PATTERN = re.compile(r'(Bearer\s+)[A-Za-z0-9\-._~+/]+=*', re.IGNORECASE)
API_KEY_PATTERN = re.compile(r'(?:api[_-]?key|secret[_-]?key|access[_-]?token)[\s:=]+[\'"]?([A-Za-z0-9_\-]{16,})[\'"]?', re.IGNORECASE)

# Standard redaction placeholders to ignore during anonymization validation
REDACTED_TOKENS = {
    "[REDACTED_EMAIL]",
    "[REDACTED_PHONE]",
    "[REDACTED_SSN]",
    "[REDACTED_CARD_NUMBER]",
    "[REDACTED_BANK_ACCOUNT]",
    "[REDACTED_API_KEY]",
    "[REDACTED_TOKEN]",
}


def mask_pii(text: Optional[str]) -> str:
    """
    Scrub high-risk Personally Identifiable Information (PII) and secret credentials 
    from logs and agent reasoning traces.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    if not text:
        return ""
    
    sanitized = text
    # Mask API keys and Bearer tokens
    sanitized = API_KEY_PATTERN.sub(r'\1[REDACTED_API_KEY]', sanitized)
    sanitized = BEARER_TOKEN_PATTERN.sub(r'\1[REDACTED_TOKEN]', sanitized)
    
    # Mask Financial / Government IDs
    sanitized = CREDIT_CARD_PATTERN.sub(r'[REDACTED_CARD_NUMBER]', sanitized)
    sanitized = BANK_ACCOUNT_PATTERN.sub(r'[REDACTED_BANK_ACCOUNT]', sanitized)
    sanitized = SSN_PATTERN.sub(r'[REDACTED_SSN]', sanitized)
    
    # Mask Communication coordinates
    sanitized = EMAIL_PATTERN.sub(r'[REDACTED_EMAIL]', sanitized)
    sanitized = PHONE_PATTERN.sub(r'[REDACTED_PHONE]', sanitized)
    
    return sanitized


def validate_anonymization(payload: Union[Dict[str, Any], List[Any], str, Any]) -> Tuple[bool, List[str]]:
    """
    Validates whether a decision payload or text block contains exposed, unmasked PII
    or sensitive credentials (credit cards, SSNs, unmasked emails, bank accounts, API keys).
    
    Strictly checks isinstance(value, str) before applying any regex patterns, safely skipping
    integers, floats, booleans, and None values to prevent TypeErrors.
    
    Returns:
        Tuple[bool, List[str]]:
            - True if payload is completely clean/anonymized.
            - False if unmasked sensitive data was detected.
            - List of specific violation descriptions.
    """
    violations: List[str] = []

    def _extract_all_strings(obj: Any) -> List[str]:
        texts: List[str] = []
        if isinstance(obj, str):
            texts.append(obj)
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(k, str):
                    texts.append(k)
                texts.extend(_extract_all_strings(v))
        elif isinstance(obj, (list, tuple, set)):
            for item in obj:
                texts.extend(_extract_all_strings(item))
        elif hasattr(obj, "model_dump"):
            texts.extend(_extract_all_strings(obj.model_dump()))
        # Non-string types (int, float, bool, None) are skipped
        return texts

    strings_to_scan = _extract_all_strings(payload)

    for text in strings_to_scan:
        # Strictly ensure value is a string before evaluating regexes
        if not isinstance(text, str) or not text:
            continue

        # Check for unmasked Credit Card numbers
        cc_matches = CREDIT_CARD_PATTERN.findall(text)
        for m in cc_matches:
            if isinstance(m, str) and not any(token in m for token in REDACTED_TOKENS):
                digits_only = re.sub(r'\D', '', m)
                if len(digits_only) in (15, 16):
                    violations.append(f"Unmasked Credit Card detected: '***{digits_only[-4:]}'")

        # Check for unmasked SSNs
        ssn_matches = SSN_PATTERN.findall(text)
        for m in ssn_matches:
            if isinstance(m, str) and "[REDACTED_SSN]" not in m:
                violations.append("Unmasked Social Security Number (SSN) detected")

        # Check for unmasked Bank Accounts / IBAN
        bank_matches = BANK_ACCOUNT_PATTERN.findall(text)
        for m in bank_matches:
            if isinstance(m, str) and "[REDACTED_BANK_ACCOUNT]" not in m:
                violations.append("Unmasked Bank Account / Routing / IBAN detected")

        # Check for exposed API Keys / Secret tokens
        key_matches = API_KEY_PATTERN.findall(text)
        for m in key_matches:
            if isinstance(m, str) and "[REDACTED_API_KEY]" not in m:
                violations.append("Unmasked API Key / Secret Token detected")

        # Check for exposed Bearer Tokens
        bearer_matches = BEARER_TOKEN_PATTERN.findall(text)
        for m in bearer_matches:
            if isinstance(m, str) and "[REDACTED_TOKEN]" not in m:
                violations.append("Unmasked Bearer Token detected")

        # Check for unmasked email addresses
        email_matches = EMAIL_PATTERN.findall(text)
        for m in email_matches:
            if isinstance(m, str) and "[REDACTED_EMAIL]" not in m and not m.endswith("@acme.corp.redacted"):
                violations.append(f"Unmasked Email address detected: '{m}'")

        # Check for unmasked Phone numbers
        phone_matches = PHONE_PATTERN.findall(text)
        for m in phone_matches:
            if isinstance(m, str) and "[REDACTED_PHONE]" not in m:
                # Avoid flagging brief digit patterns that aren't valid phones
                digits_only = re.sub(r'\D', '', m)
                if len(digits_only) >= 10:
                    violations.append(f"Unmasked Phone number detected: '***{digits_only[-4:]}'")

    is_clean = (len(violations) == 0)
    return is_clean, violations


class PIIScrubbingFormatter(logging.Formatter):
    """Logging Formatter that automatically masks PII in all emitted log messages."""
    
    def format(self, record: logging.LogRecord) -> str:
        original_msg = super().format(record)
        return mask_pii(original_msg)


def setup_auditor_logger(name: str = "DECIDE.AuditorAgent", level: int = logging.INFO) -> logging.Logger:
    """
    Configures a production-grade, security-hardened logger with PII sanitization.
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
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
