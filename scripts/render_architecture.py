"""Renders high-resolution architecture diagram PNG for Reflex Node."""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)
IMG_PATH = DOCS_DIR / "reflex-node-architecture.png"


def create_architecture_diagram():
    # Canvas
    width, height = 1240, 840
    img = Image.new("RGBA", (width, height), "#0a0c10")
    draw = ImageDraw.Draw(img)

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
    font_title = load_font(bold_fonts, 24)
    font_header = load_font(bold_fonts, 16)
    font_sub = load_font(regular_fonts, 12)
    font_bold = load_font(bold_fonts, 13)

    # Header Title
    draw.text((40, 25), "REFLEX NODE: COMPLETE EDGE RELEASE ARCHITECTURE", fill="#f0f3f6", font=font_title)
    draw.text((40, 58), "Track: Taskmaster | Recovery Engine: Fallback Assembly | Detector: Back-Runner Signal Bridge", fill="#38bdf8", font=font_sub)

    # Box 1: Windows Release Target & Detector
    draw.rounded_rectangle([40, 95, 380, 360], radius=8, fill="#11141a", outline="#3b82f6", width=2)
    draw.text((55, 110), "1. Workload & Back-Runner", fill="#60a5fa", font=font_header)
    draw.text((55, 140), "- Target: examples/release_target/service.py\n- Dynamic loopback port (127.0.0.1:0)\n- Real FastAPI HTTP probe: HTTP 503\n- Native Windows OS Notification\n- Background daemon (reflexd) with PID lock\n- Zero browser dependency for detection", fill="#94a3b8", font=font_sub, spacing=5)

    # Box 2: Four Gemini Capability Agents
    draw.rounded_rectangle([410, 95, 800, 360], radius=8, fill="#11141a", outline="#10b981", width=2)
    draw.text((425, 110), "2. Gemini Capability Agents", fill="#34d399", font=font_header)
    draw.text((425, 140), "- Google GenAI SDK (gemini-3.6-flash)\n- 4 capability agents:\n  Investigator (diagnose, map)\n  Repair (hotfix work items)\n  Release (rollback, smoke check)\n  Scope (de-scope features, manifest)\n- Structured JSON schema validation", fill="#94a3b8", font=font_sub, spacing=5)

    # Box 3: OR-Tools Coalition Solver
    draw.rounded_rectangle([830, 95, 1200, 360], radius=8, fill="#11141a", outline="#f59e0b", width=2)
    draw.text((845, 110), "3. OR-Tools CP-SAT Solver", fill="#fbbf24", font=font_header)
    draw.text((845, 140), "- Integer Programming Optimizer:\n  Award 1: [investigator, repair, release]\n  Repair unavailable -> Award invalidated\n  Automatic Re-auction -> Award 2:\n  [investigator, release, scope]\n- Minimal risk, duration, and crew size", fill="#94a3b8", font=font_sub, spacing=5)

    # Box 4: Safe Action Kernel & Process Restart
    draw.rounded_rectangle([40, 390, 590, 640], radius=8, fill="#11141a", outline="#8b5cf6", width=2)
    draw.text((55, 405), "4. Safe Action Kernel & Verification", fill="#c084fc", font=font_header)
    draw.text((55, 435), "- Safe allowlisted manifest mutation (SHA-256)\n- Atomic file replace (.tmp_* -> manifest)\n- Terminate & restart owned PID on same port\n- Real post-restart HTTP probe: HTTP 200\n- Strict CAS world-version gating (1 -> 9)\n- Physical RecoveryReceipt sealed", fill="#94a3b8", font=font_sub, spacing=5)

    # Box 5: Dual Persistence & Outbound Proof
    draw.rounded_rectangle([620, 390, 1200, 640], radius=8, fill="#11141a", outline="#ec4899", width=2)
    draw.text((635, 405), "5. Dual Persistence & Outbound Proof", fill="#f472b6", font=font_header)
    draw.text((635, 435), "- Local SQLite database (WAL mode with retries)\n- Google Cloud Firestore (live cloud persistence):\n  Project: reflexnode-2787c | Database: (default)\n  Transactional CAS & proof run ledger\n- Structured JSON & Markdown proof verification\n- Secret scanner verified (0 leaked credentials)", fill="#94a3b8", font=font_sub, spacing=5)

    # Bottom Banner: Assembly Bay React UI & SSE Stream
    draw.rounded_rectangle([40, 670, 1200, 795], radius=8, fill="#161a22", outline="#323c4a", width=1)
    draw.text((55, 685), "Assembly Bay Operating Surface (React 18 + TypeScript + Vite + Tailwind CSS + SSE)", fill="#f0f3f6", font=font_bold)
    draw.text((55, 715), "Real-time SSE Stream | Mission Stage (HTTP 503 -> 200) | Assembly Field & State Fracture | Forensic Evidence Drawer", fill="#94a3b8", font=font_sub)
    draw.text((55, 745), "Same-origin SPA serving via FastAPI | Cloud Run Container Ready | 51 Passing Adversarial Tests", fill="#10b981", font=font_sub)

    # Save
    img.save(IMG_PATH, "PNG")
    print(f"Architecture diagram saved to {IMG_PATH}")


if __name__ == "__main__":
    create_architecture_diagram()
