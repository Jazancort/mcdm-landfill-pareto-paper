# -*- coding: utf-8 -*-
"""_update_baseline.py — Regenerate audit_baseline.txt from current state.

Usage:
    uv run python checks/_update_baseline.py
"""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).parent.parent

result = subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "audit_numbers.py"), "--baseline-mode"],
    capture_output=True, text=True, encoding="utf-8"
)

lines = result.stdout.splitlines()
unique = []
seen = set()
for l in lines:
    l = l.rstrip()
    if l and not l.startswith("[WARN]") and not l.startswith("[INFO]") and not l.startswith("[OK") and not l.startswith("AUDIT") and not l.startswith("=") and not l.startswith("Scanning") and not l.startswith("audit_"):
        if l not in seen:
            seen.add(l)
            unique.append(l)

baseline_path = ROOT / "checks" / "audit_baseline.txt"
baseline_path.write_text("\n".join(unique) + "\n", encoding="utf-8", newline="\n")

max_path = ROOT / "checks" / "audit_baseline_max.txt"
max_path.write_text(str(len(unique)) + "\n", encoding="utf-8", newline="\n")

print(f"Wrote {len(unique)} unique entries to {baseline_path}")
print(f"Updated max to {len(unique)}")
