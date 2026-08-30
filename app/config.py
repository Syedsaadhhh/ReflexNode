"""Configuration module for Reflex Node."""
import os
import sys
import re
from pathlib import Path
from dotenv import load_dotenv
from app.metadata import (
    PRIMARY_MODEL,
    FALLBACK_MODEL,
    PRODUCT_NAME,
    ENGINE_NAME,
    DETECTOR_NAME,
)

# Automatically setup Windows DLL directories for OR-Tools if needed
if sys.platform == "win32":
    try:
        py_dir = Path(sys.executable).parent
        if py_dir.exists():
            os.add_dll_directory(str(py_dir))
        
        site_packages = py_dir / "Lib" / "site-packages"
        if site_packages.exists():
            pikepdf_dir = site_packages / "pikepdf"
            if pikepdf_dir.exists():
                os.add_dll_directory(str(pikepdf_dir))
            
            ortools_libs = site_packages / "ortools" / ".libs"
            if ortools_libs.exists():
                os.add_dll_directory(str(ortools_libs))
    except Exception:
        pass

# Load .env if present
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# Core model and credential settings (prefer GEMINI_API_KEY, fallback to GOOGLE_API_KEY)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY", "")
GOOGLE_API_KEY = GEMINI_API_KEY  # Backward compatibility alias

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", PRIMARY_MODEL)
GEMINI_FALLBACK_MODEL = os.environ.get("GEMINI_FALLBACK_MODEL", FALLBACK_MODEL)

# State and event transport settings
STATE_BACKEND = os.environ.get("STATE_BACKEND", "sqlite")
EVENT_TRANSPORT = os.environ.get("EVENT_TRANSPORT", "local")

# Google Cloud Firestore settings
GOOGLE_CLOUD_PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT", "reflexnode-2787c")
FIRESTORE_DATABASE = os.environ.get("FIRESTORE_DATABASE", "(default)")
KEEP_FIRESTORE_PROOF = os.environ.get("KEEP_FIRESTORE_PROOF", "true").lower() in ("true", "1", "yes")

# GitHub integration settings
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "")
ENABLE_GITHUB_WRITE = os.environ.get("ENABLE_GITHUB_WRITE", "false").lower() in ("true", "1", "yes")

# Local SQLite persistence
SQLITE_DB_PATH = os.environ.get("SQLITE_DB_PATH", str(BASE_DIR / "reflex_node.db"))


def redact_secrets(text: str) -> str:
    """Redacts potential API keys, auth tokens, and secret strings from logs and proof output."""
    if not text:
        return text
    # Redact AIza... Gemini keys
    redacted = re.sub(r'AIza[0-9A-Za-z-_]{35}', '[REDACTED_API_KEY]', str(text))
    # Redact ghp_... / gho_... GitHub tokens
    redacted = re.sub(r'gh[pousr]_[A-Za-z0-9_]{36,}', '[REDACTED_GITHUB_TOKEN]', redacted)
    # Redact Bearer tokens
    redacted = re.sub(r'Bearer\s+[A-Za-z0-9\-\._~\+\/]+=*', 'Bearer [REDACTED_BEARER_TOKEN]', redacted)
    return redacted
