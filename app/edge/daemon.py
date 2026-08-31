"""Foreground daemon process management (reflexd) for Reflex Node Edge Runtime."""
import os
import sys
import time
import signal
import uvicorn
from pathlib import Path
from typing import Optional

LOCK_FILE = Path("reflexd.lock")


class DaemonLockError(RuntimeError):
    """Raised when another instance of reflexd is already running."""
    pass


class ReflexDaemon:
    """Manages single-instance foreground daemon lifecycle for Reflex Node."""

    def __init__(self, host: str = "127.0.0.1", port: int = 8000, config_file: str = "reflex.yaml"):
        self.host = host
        self.port = port
        self.config_file = config_file
        self.start_time = 0.0
        self.is_running = False

    def acquire_lock(self):
        """Acquires a single-instance lock file with PID."""
        if LOCK_FILE.exists():
            try:
                old_pid = int(LOCK_FILE.read_text().strip())
                # Check if process with old_pid is still active
                if os.name == "nt":
                    import ctypes
                    kernel32 = ctypes.windll.kernel32
                    handle = kernel32.OpenProcess(0x1000, False, old_pid)
                    if handle != 0:
                        kernel32.CloseHandle(handle)
                        raise DaemonLockError(f"reflexd is already running with PID {old_pid}")
                else:
                    os.kill(old_pid, 0)
                    raise DaemonLockError(f"reflexd is already running with PID {old_pid}")
            except (ValueError, ProcessLookupError, PermissionError):
                pass  # Stale lock file

        LOCK_FILE.write_text(str(os.getpid()))

    def release_lock(self):
        """Removes daemon lock file."""
        try:
            if LOCK_FILE.exists():
                LOCK_FILE.unlink()
        except Exception:
            pass

    def run_foreground(self):
        """Runs the daemon in the foreground."""
        self.acquire_lock()
        self.start_time = time.time()
        self.is_running = True

        print(f"\n=======================================================")
        print(f"  REFLEX NODE — EDGE RUNTIME DAEMON (reflexd)")
        print(f"=======================================================")
        print(f"PID         : {os.getpid()}")
        print(f"API Binding : http://{self.host}:{self.port}")
        print(f"Config      : {self.config_file}")
        print(f"Mode        : Foreground (Press Ctrl+C to stop)")
        print(f"=======================================================\n")

        def handle_shutdown(sig, frame):
            print("\n[DAEMON] Shutting down reflexd...")
            self.release_lock()
            sys.exit(0)

        signal.signal(signal.SIGINT, handle_shutdown)
        signal.signal(signal.SIGTERM, handle_shutdown)

        try:
            from app.main import app
            uvicorn.run(app, host=self.host, port=self.port, log_level="info")
        finally:
            self.release_lock()


def main():
    daemon = ReflexDaemon()
    try:
        daemon.run_foreground()
    except DaemonLockError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
