"""Repository hygiene and read-only secret scanner for Reflex Node."""
import os
import re
import sys
import subprocess
from pathlib import Path

KEY_PATTERNS = [
    (re.compile(r'AIza[0-9A-Za-z-_]{35}'), 'Google API Key'),
    (re.compile(r'gh[pousr]_[A-Za-z0-9_]{36,}'), 'GitHub Token'),
    (re.compile(r'-----BEGIN (RSA|EC|OPENSSH|PRIVATE) KEY-----'), 'Private Key Header'),
    (re.compile(r'\"private_key\":\s*\"-----BEGIN'), 'Service Account Private Key'),
]


def run_secret_scan(target_dir: str = ".") -> list[tuple[str, int, str]]:
    """
    Scans candidate repository files for secrets in a strictly READ-ONLY manner.
    Never modifies, unlinks, or deletes any files or databases.
    Returns list of (file_path, line_number, secret_label).
    """
    root_path = Path(target_dir).resolve()
    candidate_files = set()

    try:
        # Get tracked files via git
        tracked = subprocess.check_output(
            ['git', 'ls-files'], cwd=str(root_path), text=True, errors='ignore'
        ).splitlines()
        candidate_files.update([root_path / f.strip() for f in tracked if f.strip()])

        # Get untracked candidate files
        status_out = subprocess.check_output(
            ['git', 'status', '--porcelain'], cwd=str(root_path), text=True, errors='ignore'
        ).splitlines()
        for line in status_out:
            if line.startswith('??'):
                rel_path = line[3:].strip().strip('"')
                candidate_files.add(root_path / rel_path)
    except Exception:
        # Fallback to directory walk
        for r, dirs, files in os.walk(str(root_path)):
            if '.git' in dirs: dirs.remove('.git')
            if '.venv' in dirs: dirs.remove('.venv')
            if '__pycache__' in dirs: dirs.remove('__pycache__')
            for f in files:
                candidate_files.add(Path(r) / f)

    found_secrets = []

    for f_path in sorted(candidate_files):
        # .env is local-only and gitignored
        if f_path.name == '.env':
            continue
        if not f_path.is_file():
            continue
        # Skip binary media files and databases
        if f_path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.gif', '.ico', '.pdf', '.exe', '.dll', '.pyc', '.db', '.sqlite'):
            continue

        try:
            lines = f_path.read_text(encoding='utf-8', errors='ignore').splitlines()
            for line_num, line_content in enumerate(lines, start=1):
                for pat, label in KEY_PATTERNS:
                    if pat.search(line_content):
                        found_secrets.append((str(f_path.relative_to(root_path) if f_path.is_relative_to(root_path) else f_path), line_num, label))
        except Exception:
            pass

    return found_secrets


if __name__ == "__main__":
    findings = run_secret_scan(".")
    if findings:
        print("[SECRET SCAN WARNING] Found potential secrets in candidate files:")
        for path, line_no, label in findings:
            print(f"  - {path}:{line_no} -> {label}")
        sys.exit(1)
    else:
        print("[SECRET SCAN PASSED] Zero secrets or credentials found in candidate repository files.")
        sys.exit(0)
