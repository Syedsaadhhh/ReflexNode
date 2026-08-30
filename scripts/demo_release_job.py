"""Simulated external release rehearsal command executing as a real child process."""
import sys
import time
import argparse
import json


def main():
    parser = argparse.ArgumentParser(description="Demo Release Process Command")
    parser.add_argument("--mode", choices=["fail", "success"], default="fail", help="Execution mode")
    parser.add_argument("--release-id", type=str, default="rel_v1.0.0", help="Target release revision")
    parser.add_argument("--duration", type=float, default=0.5, help="Simulated duration in seconds")
    args = parser.parse_args()

    # Step 1: Emit structured progress to stdout
    print(f"[RELEASE_JOB] Starting deployment pipeline for release: {args.release_id}", flush=True)
    time.sleep(args.duration * 0.4)
    print(f"[RELEASE_JOB] Compiling release manifests and migrating database schemas...", flush=True)
    time.sleep(args.duration * 0.4)

    if args.mode == "success":
        print(f"[RELEASE_JOB] All health checks passed for {args.release_id}. Deployment SUCCESS.", flush=True)
        return 0
    else:
        # Step 2: Emit structured failure to stderr and exit non-zero
        err_payload = {
            "error_type": "DEPLOYMENT_REGRESSION",
            "release_id": args.release_id,
            "failed_component": "advanced_analytics_v2",
            "error_message": "Schema migration mismatch in advanced_analytics_v2 table. Latency spike > 5000ms. Aborting.",
            "exit_code": 1,
        }
        sys.stderr.write(f"[RELEASE_JOB_FATAL] {json.dumps(err_payload)}\n")
        sys.stderr.flush()
        return 1


if __name__ == "__main__":
    sys.exit(main())
