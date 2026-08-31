"""Renders high-resolution architecture diagram PNG for Reflex Node."""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)
IMG_PATH = DOCS_DIR / "reflex-node-architecture.png"


def create_architecture_diagram():
    # Canvas
    width, height = 1200, 780
    img = Image.new("RGBA", (width, height), "#0a0e17")
    draw = ImageDraw.Draw(img)

    # Use common fonts on Linux and Windows so the generated artifact keeps
    # the same hierarchy in a clean environment.
    def load_font(candidates, size):
        for candidate in candidates:
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
        return ImageFont.load_default()

    regular_fonts = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "arial.ttf",
    ]
    bold_fonts = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "arialbd.ttf",
    ]
    font_title = load_font(bold_fonts, 26)
    font_header = load_font(bold_fonts, 18)
    font_sub = load_font(regular_fonts, 13)
    font_bold = load_font(bold_fonts, 14)

    # Header Title
    draw.text((40, 25), "REFLEX NODE: ARCHITECTURE AND EXECUTION PATH", fill="#ffffff", font=font_title)
    draw.text((40, 60), "Taskmaster | Recovery engine: Fallback Assembly | Detector: Back-Runner Signal Bridge", fill="#06b6d4", font=font_sub)

    # Box 1: Signal Bridge
    draw.rounded_rectangle([40, 100, 360, 350], radius=8, fill="#121826", outline="#3b82f6", width=2)
    draw.text((55, 115), "1. Back-Runner Signal Bridge", fill="#60a5fa", font=font_header)
    draw.text((55, 150), "- Child process (demo_release_job.py)\n- Subprocess execution (asyncio)\n- DeploymentFailureDetector\n- SHA-256 signal deduplicator\n- Level 3 autonomy policy\n- No shell-string execution", fill="#cbd5e1", font=font_sub, spacing=6)

    # Box 2: Four Gemini Agents
    draw.rounded_rectangle([400, 100, 780, 350], radius=8, fill="#121826", outline="#10b981", width=2)
    draw.text((415, 115), "2. Four Gemini Capability Agents", fill="#34d399", font=font_header)
    draw.text((415, 150), "- Google GenAI SDK (gemini-3.6-flash)\n- 4 independent instances and cards:\n  Investigator (diagnose, map)\n  Repair (hotfix, repair items)\n  Release (rollback, smoke check)\n  Scope (de-scope features, manifest)\n- Concurrent calls with source-tagged bids", fill="#cbd5e1", font=font_sub, spacing=6)

    # Box 3: OR-Tools Coalition Solver
    draw.rounded_rectangle([820, 100, 1160, 350], radius=8, fill="#121826", outline="#f59e0b", width=2)
    draw.text((835, 115), "3. OR-Tools CP-SAT Solver", fill="#fbbf24", font=font_header)
    draw.text((835, 150), "- Integer optimization:\n  1. Required capability coverage\n  2. Lower cumulative risk\n  3. Shorter completion time\n  4. Smallest viable crew\n- Deterministic coalition assembly\n- Award lifecycle state machine", fill="#cbd5e1", font=font_sub, spacing=6)

    # Box 4: Execution Policy & Runtime
    draw.rounded_rectangle([40, 380, 580, 600], radius=8, fill="#121826", outline="#8b5cf6", width=2)
    draw.text((55, 395), "4. Execution Policy & State Integrity", fill="#c084fc", font=font_header)
    draw.text((55, 430), "- ExecutionPolicy validates every mutation\n- World-version compare-and-swap (CAS)\n- Actor, award, and tool-scope checks\n- Stale award and stale bid invalidation\n- Idempotent sandbox mutations\n- Deterministic predicates decide GREEN", fill="#cbd5e1", font=font_sub, spacing=6)

    # Box 5: Dual Persistence
    draw.rounded_rectangle([620, 380, 1160, 600], radius=8, fill="#121826", outline="#ec4899", width=2)
    draw.text((635, 395), "5. Persistence & Cloud Infrastructure", fill="#f472b6", font=font_header)
    draw.text((635, 430), "- Google Cloud Firestore (live cloud mode):\n  Project: reflexnode-2787c | Database: (default)\n  Application Default Credentials (ADC)\n  Transactional CAS updates\n- SQLite (local mode with CAS)\n- Checkpoint and receipt ledger", fill="#cbd5e1", font=font_sub, spacing=6)

    # Bottom Banner: Operator UI & Telemetry
    draw.rounded_rectangle([40, 630, 1160, 740], radius=8, fill="#1a2236", outline="#334155", width=1)
    draw.text((55, 645), "Operator UI & Telemetry Stream (FastAPI + Server-Sent Events)", fill="#ffffff", font=font_bold)
    draw.text((55, 675), "Process PID | Exit code | Severity | Correlation ID | Agent bids | Solver evidence | Action receipts", fill="#94a3b8", font=font_sub)
    draw.text((55, 705), "Real subprocess rehearsal | Policy-checked actions | Firestore proof | 43 automated tests", fill="#10b981", font=font_sub)

    # Save
    img.save(IMG_PATH, "PNG")
    print(f"Architecture diagram saved to {IMG_PATH}")


if __name__ == "__main__":
    create_architecture_diagram()
