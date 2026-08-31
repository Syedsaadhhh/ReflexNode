"""CLI interface (reflex) for Reflex Node Edge Runtime."""
import sys
import os
import time
import argparse
import asyncio
import webbrowser
from pathlib import Path
from typing import List

from app.edge.config import load_reflex_config, ConfigValidationError
from app.edge.registry import ProfileRegistry
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.local_events import LocalEventTransport
from app.adapters.ops_sandbox import OpsSandbox
from app.adapters.github_issues import GitHubIssueAdapter
from app.agents.factory import AgentFactory
from app.execution.orchestrator import MissionOrchestrator
from app.detection.backrunner import BackRunnerBridge
from app.edge.notifications import NotificationAdapter
from app.config import SQLITE_DB_PATH, GEMINI_API_KEY, GEMINI_MODEL, GEMINI_FALLBACK_MODEL


def cmd_init(args):
    """Initializes reflex.yaml and reference release workspace if needed."""
    cfg_path = Path("reflex.yaml")
    if cfg_path.exists():
        print(f"[EXISTS] reflex.yaml already exists at {cfg_path.resolve()}")
    else:
        # Create default reflex.yaml
        content = """version: 1
workspace:
  id: reflex-reference-service
  root: examples/release_target

profiles:
  local-release:
    type: local_service_release
    description: "Monitors and recovers local FastAPI reference service release"
    start_argv:
      - python
      - service.py
      - --manifest
      - release_manifest.json
      - --port
      - "${REFLEX_ASSIGNED_PORT}"
    health:
      url: "http://127.0.0.1:${REFLEX_ASSIGNED_PORT}/health"
      timeout_seconds: 10
      healthy_status: 200
    triggers:
      nonzero_exit: true
      unhealthy_http: true
      timeout: true
    recovery:
      last_good_manifest: last_good_manifest.json
      mutable_manifest: release_manifest.json
      max_attempts: 2
    permissions:
      automatic:
        - inspect_bounded_process_output
        - read_release_manifest
        - run_health_check
        - restore_allowlisted_manifest
        - restart_owned_process
        - write_recovery_receipt
      approval_required: []
"""
        cfg_path.write_text(content, encoding="utf-8")
        print(f"[CREATED] reflex.yaml created successfully at {cfg_path.resolve()}")

    ref_dir = Path("examples/release_target")
    if not ref_dir.exists():
        ref_dir.mkdir(parents=True, exist_ok=True)
        print(f"[CREATED] Reference workspace directory created at {ref_dir.resolve()}")


def cmd_validate(args):
    """Validates reflex.yaml syntax and security boundaries."""
    cfg_path = Path(args.config or "reflex.yaml")
    try:
        ws_cfg = load_reflex_config(cfg_path)
        print(f"\n[VALIDATION PASSED] Configuration is valid and secure.")
        print(f"  Workspace ID : {ws_cfg.workspace_id}")
        print(f"  Root Path    : {ws_cfg.root}")
        print(f"  Profiles     : {list(ws_cfg.profiles.keys())}")
        for pid, p in ws_cfg.profiles.items():
            print(f"    - [{pid}] Type: {p.type.value}, Automatic Perms: {p.permissions.automatic}")
        print()
    except ConfigValidationError as e:
        print(f"\n[VALIDATION FAILED] Security/Config Error: {e}\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n[VALIDATION ERROR] {e}\n")
        sys.exit(1)


def cmd_profiles(args):
    """Lists registered job profiles and enabled status."""
    registry = ProfileRegistry(args.config or "reflex.yaml")
    profiles = registry.list_profiles()
    print("\nRegistered Job Profiles:")
    print("-------------------------------------------------------")
    for p in profiles:
        status_str = "ENABLED" if p.enabled else "DISABLED"
        print(f"  [{status_str}] {p.id}")
        print(f"    Type        : {p.type.value}")
        print(f"    Description : {p.description}")
        print(f"    Command     : {' '.join(p.start_argv)}")
        if p.health:
            print(f"    Health Check: {p.health.url}")
        print()


def cmd_enable(args):
    registry = ProfileRegistry(args.config or "reflex.yaml")
    if registry.enable_profile(args.profile_id):
        print(f"[SUCCESS] Profile '{args.profile_id}' enabled.")
    else:
        print(f"[ERROR] Profile '{args.profile_id}' not found.")
        sys.exit(1)


def cmd_disable(args):
    registry = ProfileRegistry(args.config or "reflex.yaml")
    if registry.disable_profile(args.profile_id):
        print(f"[SUCCESS] Profile '{args.profile_id}' disabled.")
    else:
        print(f"[ERROR] Profile '{args.profile_id}' not found.")
        sys.exit(1)


def cmd_run(args):
    """Executes the prevalidated job profile release workflow."""
    async def _async_run():
        store = SQLiteStore(SQLITE_DB_PATH)
        transport = LocalEventTransport()
        factory = AgentFactory(
            google_api_key=GEMINI_API_KEY if not args.deterministic else "",
            model_name=GEMINI_MODEL,
            fallback_model_name=GEMINI_FALLBACK_MODEL,
        )
        sandbox = OpsSandbox()
        github_adapter = GitHubIssueAdapter()
        orchestrator = MissionOrchestrator(
            store=store,
            transport=transport,
            agent_factory=factory,
            sandbox=sandbox,
            github_adapter=github_adapter,
            use_gemini=not args.deterministic and bool(GEMINI_API_KEY),
        )
        bridge = BackRunnerBridge(
            orchestrator=orchestrator,
            autonomy_level=3,
            cooldown_seconds=0.0,
        )

        mission_id = f"mission_edge_{int(time.time())}"
        orchestrator.seed_initial_mission(mission_id)

        print(f"\n=======================================================")
        print(f"  REFLEX NODE — EXECUTING PROFILE: {args.profile_id}")
        print(f"=======================================================")
        print(f"Mission ID : {mission_id}")
        print(f"Bidding    : {'Deterministic' if args.deterministic else 'Live Gemini'}")
        print(f"=======================================================\n")

        result = await bridge.run_edge_release(
            profile_id=args.profile_id,
            mission_id=mission_id,
            config_file=args.config or "reflex.yaml",
            pace_delay=0.3,
        )

        status = result.get("status")
        print("\n-------------------------------------------------------")
        print(f"Execution Result: {status}")
        if status == "RECOVERED_GREEN":
            receipt = result.get("receipt", {})
            print(f"  Receipt ID      : {receipt.get('receipt_id')}")
            print(f"  Health Status   : {receipt.get('initial_health_status')} -> {receipt.get('final_health_status')}")
            print(f"  Revision Change : {receipt.get('initial_revision')} -> {receipt.get('final_revision')}")
            print(f"  Manifest Hashes : {receipt.get('manifest_before_hash')[:10]}... -> {receipt.get('manifest_after_hash')[:10]}...")
            print("[SUCCESS] Release recovered and verified.")
            return 0
        else:
            print(f"[FAILED] {result}")
            return 1

    sys.exit(asyncio.run(_async_run()))


def cmd_status(args):
    """Checks daemon status and recent missions."""
    lock_file = Path("reflexd.lock")
    is_running = False
    pid = None
    if lock_file.exists():
        try:
            pid = int(lock_file.read_text().strip())
            is_running = True
        except Exception:
            pass

    print("\nReflex Node Edge Runtime Status:")
    print("-------------------------------------------------------")
    print(f"  Daemon Running  : {'YES (PID ' + str(pid) + ')' if is_running else 'NO (Stopped)'}")
    print(f"  API Endpoint    : http://127.0.0.1:8000")
    print(f"  Database        : {SQLITE_DB_PATH}")

    store = SQLiteStore(SQLITE_DB_PATH)
    latest_events = store.get_events("mission_edge_001", limit=5)
    print(f"  Recent Events   : {len(latest_events)} found")
    print()


def cmd_open(args):
    """Opens Assembly Bay UI in default browser."""
    url = "http://127.0.0.1:8000"
    print(f"Opening Assembly Bay at {url}...")
    webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser(prog="reflex", description="Reflex Node CLI")
    subparsers = parser.add_subparsers(dest="command", help="Reflex command")

    # init
    p_init = subparsers.add_parser("init", help="Initialize workspace configuration")
    p_init.add_argument("--reference", action="store_true", help="Initialize reference release target")

    # validate
    p_val = subparsers.add_parser("validate", help="Validate reflex.yaml configuration")
    p_val.add_argument("--config", type=str, default="reflex.yaml", help="Path to config file")

    # profiles
    p_prof = subparsers.add_parser("profiles", help="List registered job profiles")
    p_prof.add_argument("--config", type=str, default="reflex.yaml", help="Path to config file")

    # enable
    p_en = subparsers.add_parser("enable", help="Enable a job profile")
    p_en.add_argument("profile_id", type=str, help="Profile ID to enable")
    p_en.add_argument("--config", type=str, default="reflex.yaml", help="Path to config file")

    # disable
    p_dis = subparsers.add_parser("disable", help="Disable a job profile")
    p_dis.add_argument("profile_id", type=str, help="Profile ID to disable")
    p_dis.add_argument("--config", type=str, default="reflex.yaml", help="Path to config file")

    # run
    p_run = subparsers.add_parser("run", help="Run a registered release profile")
    p_run.add_argument("profile_id", type=str, help="Profile ID to run")
    p_run.add_argument("--deterministic", action="store_true", help="Run with deterministic bidders")
    p_run.add_argument("--config", type=str, default="reflex.yaml", help="Path to config file")

    # status
    p_stat = subparsers.add_parser("status", help="Show runtime status")

    # open
    p_open = subparsers.add_parser("open", help="Open Assembly Bay in browser")

    args = parser.parse_args()

    if args.command == "init":
        cmd_init(args)
    elif args.command == "validate":
        cmd_validate(args)
    elif args.command == "profiles":
        cmd_profiles(args)
    elif args.command == "enable":
        cmd_enable(args)
    elif args.command == "disable":
        cmd_disable(args)
    elif args.command == "run":
        cmd_run(args)
    elif args.command == "status":
        cmd_status(args)
    elif args.command == "open":
        cmd_open(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
