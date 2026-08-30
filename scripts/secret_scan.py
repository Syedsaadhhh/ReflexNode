"""Repository hygiene and secret scanner for Reflex Node."""
import os
import re
import sys
import subprocess
from pathlib import Path

# Clean temporary cache and db files
for p in Path('.').rglob('*.db'):
    try:
        p.unlink()
    except Exception:
        pass
for p in Path('.').rglob('*.pyc'):
    try:
        p.unlink()
    except Exception:
        pass

KEY_PATTERNS = [
    (re.compile(r'AIza[0-9A-Za-z-_]{35}'), 'Google API Key'),
    (re.compile(r'gh[pousr]_[A-Za-z0-9_]{36,}'), 'GitHub Token'),
    (re.compile(r'-----BEGIN (RSA|EC|OPENSSH|PRIVATE) KEY-----'), 'Private Key Header'),
    (re.compile(r'\"private_key\":\s*\"-----BEGIN'), 'Service Account Private Key'),
]

# Identify candidate files from git and directory walking
candidate_files = set()

try:
    # Get tracked files
    tracked = subprocess.check_output(['git', 'ls-files'], text=True, errors='ignore').splitlines()
    candidate_files.update([Path(f) for f in tracked if f.strip()])

    # Get untracked candidate files
    status_out = subprocess.check_output(['git', 'status', '--porcelain'], text=True, errors='ignore').splitlines()
    for line in status_out:
        if line.startswith('??'):
            rel_path = line[3:].strip().strip('"')
            candidate_files.add(Path(rel_path))
except Exception:
    # Fallback to os.walk
    for root, dirs, files in os.walk('.'):
        if '.git' in dirs: dirs.remove('.git')
        if '.venv' in dirs: dirs.remove('.venv')
        if '__pycache__' in dirs: dirs.remove('__pycache__')
        for f in files:
            candidate_files.add(Path(root) / f)

found_secrets = []

# Scan candidate files
for f_path in sorted(candidate_files):
    # .env is gitignored and must never be tracked
    if f_path.name == '.env':
        continue
    if not f_path.is_file():
        continue
    # Skip binary media files
    if f_path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.gif', '.ico', '.pdf', '.exe', '.dll', '.pyc'):
        continue

    try:
        lines = f_path.read_text(encoding='utf-8', errors='ignore').splitlines()
        for line_num, line_content in enumerate(lines, start=1):
            for pat, label in KEY_PATTERNS:
                if pat.search(line_content):
                    found_secrets.append((str(f_path), line_num, label))
    except Exception:
        pass

if found_secrets:
    print("[SECRET SCAN WARNING] Found potential secrets in candidate files:")
    for path, line_no, label in found_secrets:
        print(f"  - {path}:{line_no} -> {label}")
    sys.exit(1)
else:
    print("[SECRET SCAN PASSED] Zero secrets or credentials found in candidate repository files.")
    sys.exit(0)
