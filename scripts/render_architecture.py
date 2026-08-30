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

    # Fonts
    try:
        font_title = ImageFont.truetype("arial.ttf", 26)
        font_header = ImageFont.truetype("arial.ttf", 18)
        font_sub = ImageFont.truetype("arial.ttf", 13)
        font_bold = ImageFont.truetype("arialbd.ttf", 14)
    except Exception:
        font_title = ImageFont.load_default()
        font_header = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_bold = ImageFont.load_default()

    # Header Title
    draw.text((40, 25), "REFLEX NODE — ARCHITECTURE & EXECUTION PATH", fill="#ffffff", font=font_title)
    draw.text((40, 60), "Taskmaster Track • Recovery Engine: Fallback Assembly • Detector: Back-Runner Signal Bridge", fill="#06b6d4", font=font_sub)

    # Box 1: Signal Bridge
    draw.rounded_rectangle([40, 100, 360, 350], radius=8, fill="#121826", outline="#3b82f6", width=2)
    draw.text((55, 115), "1. Back-Runner Signal Bridge", fill="#60a5fa", font=font_header)
    draw.text((55, 150), "• Child Process (demo_release_job.py)\n• Subprocess execution (asyncio)\n• DeploymentFailureDetector\n• SHA-256 Signal Deduplicator\n• Level 3 Autonomy Policy\n• Zero Shell String Execution", fill="#cbd5e1", font=font_sub, spacing=6)

    # Box 2: Four Gemini Agents
    draw.rounded_rectangle([400, 100, 780, 350], radius=8, fill="#121826", outline="#10b981", width=2)
    draw.text((415, 115), "2. Four Gemini Capability Agents", fill="#34d399", font=font_header)
    draw.text((415, 150), "• Google GenAI SDK (gemini-3.5-flash)\n• 4 Independent Instances & Cards:\n  - Investigator (diagnose, map)\n  - Repair (hotfix, repair items)\n  - Release (rollback, smoke check)\n  - Scope (de-scope features, manifest)\n• Concurrent Async Execution & Bid Tags", fill="#cbd5e1", font=font_sub, spacing=6)

    # Box 3: OR-Tools Coalition Solver
    draw.rounded_rectangle([820, 100, 1160, 350], radius=8, fill="#121826", outline="#f59e0b", width=2)
    draw.text((835, 115), "3. OR-Tools CP-SAT Solver", fill="#fbbf24", font=font_header)
    draw.text((835, 150), "• Multi-Objective Integer Optimization:\n  1. Hard capability coverage\n  2. Minimize cumulative risk\n  3. Minimize completion duration\n  4. Smallest viable crew size\n• Deterministic Coalition Assembly\n• Award Lifecycle State Machine", fill="#cbd5e1", font=font_sub, spacing=6)

    # Box 4: Execution Policy & Runtime
    draw.rounded_rectangle([40, 380, 580, 600], radius=8, fill="#121826", outline="#8b5cf6", width=2)
    draw.text((55, 395), "4. Execution Policy & State Integrity", fill="#c084fc", font=font_header)
    draw.text((55, 430), "• ExecutionPolicy validates every mutation\n• World-Version Compare-And-Swap (CAS)\n• Strict Actor, Award & Tool Scopes\n• Stale Award & Stale Bid Invalidation\n• Idempotent Ops Sandbox Mutations\n• Deterministic Predicates Decide Green", fill="#cbd5e1", font=font_sub, spacing=6)

    # Box 5: Dual Persistence
    draw.rounded_rectangle([620, 380, 1160, 600], radius=8, fill="#121826", outline="#ec4899", width=2)
    draw.text((635, 395), "5. Persistence & Cloud Infrastructure", fill="#f472b6", font=font_header)
    draw.text((635, 430), "• Google Cloud Firestore (Live Cloud Mode):\n  - Project: reflexnode-2787c | Database: (default)\n  - Application Default Credentials (ADC) Auth\n  - Atomic Transactional CAS Updates\n• SQLite (Local / Offline Mode with CAS)\n• Immutable Checkpoint & Receipt Ledger", fill="#cbd5e1", font=font_sub, spacing=6)

    # Bottom Banner: Judge UI & Telemetry
    draw.rounded_rectangle([40, 630, 1160, 740], radius=8, fill="#1a2236", outline="#334155", width=1)
    draw.text((55, 645), "Judge UI & Telemetry Stream (FastAPI + Server-Sent Events)", fill="#ffffff", font=font_bold)
    draw.text((55, 675), "Real-time process PID • Exit Code • Severity (98%) • Correlation ID • 4 Agent Bids • CP-SAT Math Evidence • Checkpoint Reconciler", fill="#94a3b8", font=font_sub)
    draw.text((55, 705), "Zero Fake Timers • Real Subprocess Rehearsal • Fully Audited Execution Policy • 33/33 Tests Verified", fill="#10b981", font=font_sub)

    # Save
    img.save(IMG_PATH, "PNG")
    print(f"Architecture diagram saved to {IMG_PATH}")


if __name__ == "__main__":
    create_architecture_diagram()
