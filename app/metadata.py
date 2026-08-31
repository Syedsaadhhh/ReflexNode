"""Canonical product metadata for Reflex Node."""

PRODUCT_NAME = "Reflex Node"
ENGINE_NAME = "Fallback Assembly"
DETECTOR_NAME = "Back-Runner Signal Bridge"
TRACK = "Taskmaster"
VERSION = "1.0.0"

PRIMARY_MODEL = "gemini-3.6-flash"
FALLBACK_MODEL = ""  # Disabled by default unless explicitly configured with a verified Gemini 3.5+ model
FRAMEWORK = "Google GenAI SDK"
CLOUD_SERVICE = "Google Cloud Firestore"

LICENSE_OWNER = "Syed Muhammad Saad"
LICENSE_YEAR = 2026
PROJECT_START_DATE = "August 28, 2026"
PROJECT_START_DATE_DEVPOST = "08-28-26"

LOCKED_PITCH = (
    "When a deadline-critical release process fails, Reflex Node detects it in the background, "
    "asks independent Gemini capability agents to bid for the recovery work, uses OR-Tools to assemble "
    "the smallest authorized crew, and reforms that crew automatically if its first plan fails."
)
