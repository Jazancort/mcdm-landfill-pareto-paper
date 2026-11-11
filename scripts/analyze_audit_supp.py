# -*- coding: utf-8 -*-
"""analyze_audit_supp.py — Analyze and pre-classify supplementary.tex literals.

Reads results/audit_supp_classified.csv and the supplementary.tex source
to assign preliminary categories based on context patterns.

Categories:
  (i)  tabela de dados -> ficheiro gerado com SHA + \\input
  (ii) estatistica no texto -> macro
  (iii) constante declarada no PRESPEC -> design_constants.txt
  (iv) tabela historica/proveniencia -> decisao do utilizador

Usage:
    uv run python scripts/analyze_audit_supp.py
"""
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
SUPP = ROOT / "paper" / "manuscript" / "supplementary.tex"
CSV_IN = ROOT / "results" / "audit_supp_classified.csv"
CSV_OUT = ROOT / "results" / "audit_supp_classified.csv"

rows = list(csv.DictReader(open(CSV_IN, encoding="utf-8")))
supp_rows = [r for r in rows if r["file"] == "supplementary.tex"]

# Read supplementary.tex to get section context
supp_lines = SUPP.read_text(encoding="utf-8").splitlines()

def get_section(lineno):
    """Find the nearest \\section or \\subsection above lineno."""
    lineno = int(lineno)
    for i in range(lineno - 2, -1, -1):
        l = supp_lines[i]
        m = re.match(r"\\(?:sub)*section\*?\{([^}]+)\}", l)
        if m:
            return m.group(1)[:50]
        m = re.match(r"\\label\{([^}]+)\}", l)
        if m:
            return m.group(1)[:50]
    return "?"

# Pre-classify based on context patterns
def classify(row):
    ctx = row["context"]
    lineno = int(row["line"])
    line = supp_lines[lineno - 1] if lineno <= len(supp_lines) else ""

    # (i) Table data rows (& separated, many numbers per line)
    if ctx.count("&") >= 2 or re.search(r"\\\\", ctx):
        return "i", "tabela de dados"

    # (ii) Statistics in text: r=, R^2=, p=, CI, pp
    if re.search(r"r=|R\s*}=|p=|CI|~pp|\\tau|\\rho|\\beta|\\alpha", ctx):
        return "ii", "estatistica no texto"

    # (iii) PRESPEC constants: thresholds, N declared
    if re.search(r"threshold|PRESPEC|p_\\text|n=|N=|\\kappa=", ctx):
        return "iii", "constante PRESPEC"

    # (iv) Provenance table (line 1000+)
    if lineno >= 990 and lineno <= 1050:
        return "iv", "tabela proveniencia"

    # (i) Santiago data tables (lines 1160-1220)
    if 1150 <= lineno <= 1270:
        return "i", "tabela Santiago"

    # (i) E5/E6 data tables
    if 180 <= lineno <= 210:
        return "i", "tabela E5/E6"

    # (ii) Text statistics
    if re.search(r"pp|percent|\\%", ctx):
        return "ii", "estatistica no texto"

    return "?", "nao classificado"

# Apply classification
by_cat = defaultdict(list)
for r in supp_rows:
    cat, note = classify(r)
    r["category"] = cat
    r["notes"] = note
    by_cat[cat].append(r)

# Print summary
print(f"supplementary.tex: {len(supp_rows)} literals")
print()
for cat in sorted(by_cat.keys()):
    items = by_cat[cat]
    print(f"Category ({cat}): {len(items)} literals")
    for r in items[:5]:
        sec = get_section(r["line"])
        print(f"  L{r['line']:4s}  {r['literal']:8s}  [{sec}]  {r['context'][:50]}")
    if len(items) > 5:
        print(f"  ... and {len(items)-5} more")
    print()

# Write back
with open(CSV_OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["file", "line", "literal", "context", "category", "notes"])
    w.writeheader()
    for r in rows:
        if r["file"] == "supplementary.tex":
            cat, note = classify(r)
            r["category"] = cat
            r["notes"] = note
        w.writerow(r)
print(f"Updated {CSV_OUT}")
