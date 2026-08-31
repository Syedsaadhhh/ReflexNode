"""Comprehensive shared secret redaction boundary for Reflex Node Edge Runtime."""
import re
from typing import Any, Dict, List, Union

SECRET_PATTERNS = [
    (re.compile(r'AIza[0-9A-Za-z-_]{35}'), '[REDACTED_GOOGLE_API_KEY]'),
    (re.compile(r'gh[pousr]_[A-Za-z0-9_]{36,}'), '[REDACTED_GITHUB_TOKEN]'),
    (re.compile(r'Bearer\s+[A-Za-z0-9\-\._~\+\/]+=*', re.IGNORECASE), 'Bearer [REDACTED_BEARER_TOKEN]'),
    (re.compile(r'-----BEGIN (RSA|EC|OPENSSH|PRIVATE) KEY-----[^-]+-----END (RSA|EC|OPENSSH|PRIVATE) KEY-----', re.DOTALL), '[REDACTED_PRIVATE_KEY]'),
    (re.compile(r'\"private_key\":\s*\"[^\"]+\"'), '\"private_key\": \"[REDACTED_PRIVATE_KEY]\"'),
    (re.compile(r'(password|secret|api_key|token)\s*[:=]\s*[\'"][^\'"]+[\'"]', re.IGNORECASE), r'\1: "[REDACTED]"'),
]


def redact_all_secrets(text: str) -> str:
    """Redacts all sensitive tokens, credentials, private keys, and secrets from text."""
    if not text or not isinstance(text, str):
        return "" if text is None else str(text)

    redacted = text
    for pattern, replacement in SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def redact_evidence_dict(obj: Any) -> Any:
    """Recursively traverses dictionaries, lists, and primitives to redact sensitive content."""
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            # If key indicates secret
            if any(s in str(k).lower() for s in ["api_key", "secret", "token", "password", "private_key"]):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = redact_evidence_dict(v)
        return cleaned
    elif isinstance(obj, list):
        return [redact_evidence_dict(item) for item in obj]
    elif isinstance(obj, str):
        return redact_all_secrets(obj)
    else:
        return obj
