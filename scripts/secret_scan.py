"""Repository hygiene and secret scanner for Reflex Node."""
import os
import re
import sys
from pathlib import Path

# Clean cache and db files
for p in Path('.').rglob('*.db'):
    try: p.unlink()
    except Exception: pass
for p in Path('.').rglob('*.pyc'):
    try: p.unlink()
    except Exception: pass

key_patterns = [
    (r'AIza[0-9A-Za-z-_]{35}', 'Google API Key'),
    (r'gh[pousr]_[A-Za-z0-9_]{36,}', 'GitHub Token'),
    (r'-----BEGIN (RSA|EC|OPENSSH|PRIVATE) KEY-----', 'Private Key Header'),
    (r'\"private_key\":\s*\"-----BEGIN', 'Service Account Private Key'),
]

found_secrets = []
for root, dirs, files in os.walk('.'):
    if '.git' in dirs: dirs.remove('.git')
    if '.venv' in dirs: dirs.remove('.venv')
    if '__pycache__' in dirs: dirs.remove('__pycache__')
    
    for f in files:
        if f in ('.env', '.env.local', '.env.production'):
            continue  # Ignore local uncommitted .env
        if f.endswith(('.py', '.json', '.md', '.html', '.txt', '.example', '.yml', '.yaml')):
            f_path = Path(root) / f
            try:
                content = f_path.read_text(encoding='utf-8', errors='ignore')
                for pat, label in key_patterns:
                    if re.search(pat, content):
                        found_secrets.append((str(f_path), label))
            except Exception:
                pass

if found_secrets:
    print("[SECRET SCAN WARNING] Found potential secrets in candidate files:")
    for path, label in found_secrets:
        print(f"  - {path}: {label}")
    sys.exit(1)
else:
    print("[SECRET SCAN PASSED] Zero secrets or credentials found in candidate repository files.")
    sys.exit(0)
