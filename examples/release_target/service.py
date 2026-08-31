"""Reference candidate release service for Reflex Node Edge Runtime."""
import argparse
import json
import os
import sys
from pathlib import Path
from fastapi import FastAPI, Response, status
import uvicorn

app = FastAPI(title="Reflex Reference Release Service")

# Manifest file path determined by CLI argument
MANIFEST_PATH = Path("release_manifest.json")


def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        return {
            "revision": "unknown",
            "optional_features": [],
            "expected_health": "unknown",
        }
    try:
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        return {
            "revision": "corrupted",
            "optional_features": [],
            "error": str(e),
        }


@app.get("/health")
def health_check(response: Response):
    """
    Real HTTP health check endpoint.
    Returns HTTP 503 if candidate optional feature 'advanced_analytics_v2' lacks required config.
    Returns HTTP 200 if baseline or recovered manifest is loaded without failing optional feature.
    """
    manifest = load_manifest()
    features = manifest.get("optional_features", [])
    revision = manifest.get("revision", "rev_unknown")

    if "advanced_analytics_v2" in features:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "unhealthy",
            "revision": revision,
            "failed_component": "advanced_analytics_v2",
            "reason_code": "OPTIONAL_COMPONENT_CONFIG_MISSING",
        }

    response.status_code = status.HTTP_200_OK
    return {
        "status": "healthy",
        "revision": revision,
        "active_features": features,
    }


@app.get("/version")
def version():
    manifest = load_manifest()
    return {
        "service": "reflex-reference-service",
        "pid": os.getpid(),
        "manifest": manifest,
    }


def main():
    global MANIFEST_PATH
    parser = argparse.ArgumentParser(description="Reflex Reference Service")
    parser.add_argument("--manifest", type=str, default="release_manifest.json", help="Path to release manifest")
    parser.add_argument("--port", type=int, default=8090, help="Port to listen on")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface")
    args = parser.parse_args()

    MANIFEST_PATH = Path(args.manifest).resolve()
    print(f"[SERVICE STARTING] PID={os.getpid()} Host={args.host} Port={args.port} Manifest={MANIFEST_PATH}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
