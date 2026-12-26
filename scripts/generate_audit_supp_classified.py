# -*- coding: utf-8 -*-
"""generate_audit_supp_classified.py — Classify audit literals for Ronda 3b.

Runs audit_numbers.py in baseline-mode and produces results/audit_supp_classified.csv
with all class-(c) literals, grouped by file and section, ready for manual classification.

Categories (to be filled by hand):
  (i)  tabela de dados -> ficheiro gerado com SHA + \\input
  (ii) estatistica no texto -> macro
  (iii) constante declarada no PRESPEC -> design_constants.txt
  (iv) tabela historica/proveniencia -> decisao do utilizador

Usage:
    uv run python scripts/generate_audit_supp_classified.py
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent

result = subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "audit_numbers.py"), "--baseline-mode"],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    cwd=str(ROOT)
)

rows = []
for line in result.stdout.splitlines():
    line = line.strip()
    if not line.startswith("[FAIL]"):
        continue
    m = re.match(r"\[FAIL\] (\S+):(\d+)\s+'([^']+)'\s+context: '(.*)'", line)
    if not m:
        continue
    fname, lineno, val, ctx = m.groups()
    rows.append({"file": fname, "line": lineno, "literal": val, "context": ctx, "category": "", "notes": ""})

out = ROOT / "results" / "audit_supp_classified.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["file", "line", "literal", "context", "category", "notes"])
    w.writeheader()
    for r in rows:
        w.writerow(r)

print(f"Wrote {len(rows)} rows to {out}")

# Summary by file
from collections import Counter
by_file = Counter(r["file"] for r in rows)
for fname, n in sorted(by_file.items()):
    print(f"  {fname}: {n}")
