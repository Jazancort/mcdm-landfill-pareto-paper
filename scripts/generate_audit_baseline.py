# -*- coding: utf-8 -*-
"""generate_audit_baseline.py — Generate checks/audit_baseline.txt from current audit output.

Run once to capture the current set of hand-written literals as the ratchet baseline.
After this, audit_numbers.py will WARN for literals in the baseline and FAIL for new ones.

Usage:
    uv run python scripts/generate_audit_baseline.py
"""
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
BASELINE = ROOT / "checks" / "audit_baseline.txt"

result = subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "audit_numbers.py"), "--baseline-mode"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    cwd=str(ROOT)
)

lines = []
for line in result.stdout.splitlines():
    if line.strip().startswith("[FAIL]") and "context:" in line:
        # Format: "  [FAIL] fname:lineno  'val'  context: '...'"
        lines.append(line.strip())

BASELINE.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
print(f"Wrote {len(lines)} baseline entries to {BASELINE}")
