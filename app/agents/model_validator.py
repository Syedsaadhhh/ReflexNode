"""Shared Gemini model generation validator for Reflex Node."""
import re
from typing import Optional, Tuple


def parse_gemini_generation(model_name: Optional[str]) -> Optional[Tuple[int, int]]:
    """
    Parses the generation version (major, minor) from a Gemini model name.
    Returns (major, minor) tuple or None if not a valid Gemini model name.
    Examples:
      'gemini-3.5-flash' -> (3, 5)
      'models/gemini-3.5-pro' -> (3, 5)
      'gemini-3-flash-preview' -> (3, 0)
      'gemini-4-flash' -> (4, 0)
      'gemini-2.5-flash' -> (2, 5)
    """
    if not model_name or not isinstance(model_name, str):
        return None

    cleaned = model_name.strip()
    if cleaned.startswith("models/"):
        cleaned = cleaned[len("models/"):]

    # Match the complete model identifier. A suffix is allowed only after a
    # hyphen, so malformed values such as "gemini-3.5garbage" fail closed.
    match = re.fullmatch(
        r"gemini-(\d+)(?:\.(\d+))?(?:-[a-z0-9](?:[a-z0-9._-]*[a-z0-9])?)?",
        cleaned,
        re.IGNORECASE,
    )
    if not match:
        return None

    major = int(match.group(1))
    minor = int(match.group(2)) if match.group(2) is not None else 0
    return (major, minor)


def is_gemini_35_or_newer(model_name: Optional[str]) -> bool:
    """
    Strict validation that a model is Gemini 3.5 or newer.
    Accepts:
      - Gemini 3.5+ (e.g. 'gemini-3.5-flash', 'gemini-3.5-pro', 'models/gemini-3.5-flash-001')
      - Future Gemini 4+ (e.g. 'gemini-4-flash', 'gemini-4.5-pro')
    Rejects:
      - Gemini 3.0 (e.g. 'gemini-3-flash-preview', 'gemini-3.0-flash')
      - Gemini 2.x, 1.x (e.g. 'gemini-2.5-flash', 'gemini-1.5-pro')
      - Non-Gemini or malformed names.
    """
    gen = parse_gemini_generation(model_name)
    if gen is None:
        return False

    major, minor = gen
    if major > 3:
        return True
    if major == 3 and minor >= 5:
        return True
    return False
