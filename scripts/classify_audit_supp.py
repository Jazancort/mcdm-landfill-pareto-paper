# -*- coding: utf-8 -*-
"""classify_audit_supp.py — Classify supplementary.tex literals by section.

Produces results/audit_supp_classified.csv with categories:
  (i)  tabela de dados -> ficheiro gerado com SHA + \\input
  (ii) estatistica no texto -> macro
  (iii) constante declarada no PRESPEC -> design_constants.txt
  (iv) tabela historica/proveniencia -> decisao do utilizador

Usage:
    uv run python scripts/classify_audit_supp.py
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
supp_lines = SUPP.read_text(encoding="utf-8").splitlines()

# Section boundaries (line number -> section label)
SECTIONS = [
    (19,   212,  "E5-external",    "§S1 External validity (E5 synthetic grid)"),
    (213,  305,  "E6-sensitivity", "§E6 sensitivity to TV_W target"),
    (306,  423,  "E1-prespec",     "§E1 pre-registered predictions"),
    (424,  588,  "E4-prespec",     "§E4 pre-registered design"),
    (589,  659,  "R1-posthoc",     "§R1 post hoc decision rules"),
    (660,  705,  "version-hist",   "§Version History"),
    (706,  790,  "F8-benchmark",   "§F8 benchmark circularity"),
    (791,  971,  "E5-grid",        "§E5 synthetic grid"),
    (972,  1041, "data-prov",      "§Data Provenance"),
    (1042, 1116, "orient-conv",    "§Orientation convention"),
    (1117, 1183, "sant-extract",   "§Santiago data extraction"),
    (1184, 1223, "sant-s4",        "§S4 SAW-TOPSIS per cell"),
    (1224, 1276, "sant-kappa",     "§Q2 by kappa (Santiago)"),
    (1277, 1372, "sant-depart",    "§Departures from pre-registration"),
    (1373, 9999, "sens-zdti",      "§SENS-ZDTI-DISTRIB"),
]

def get_section(lineno):
    lineno = int(lineno)
    for start, end, label, desc in SECTIONS:
        if start <= lineno <= end:
            return label, desc
    return "?", "unknown"

# Classification rules by section
SECTION_CATS = {
    "E5-external":    ("ii", "estatistica no texto — E5 external validity"),
    "E6-sensitivity": ("ii", "estatistica no texto — E6 sensitivity"),
    "E1-prespec":     ("iii", "constante PRESPEC — E1 predictions"),
    "E4-prespec":     ("iii", "constante PRESPEC — E4 design"),
    "R1-posthoc":     ("ii", "estatistica no texto — R1 post hoc"),
    "version-hist":   ("iv", "tabela historica — version history"),
    "F8-benchmark":   ("ii", "estatistica no texto — F8 benchmark"),
    "E5-grid":        ("i",  "tabela de dados — E5 grid results"),
    "data-prov":      ("iv", "tabela proveniencia — Data Provenance"),
    "orient-conv":    ("iii", "constante estrutural — orientation convention"),
    "sant-extract":   ("iii", "constante estrutural — Santiago extraction"),
    "sant-s4":        ("i",  "tabela de dados — S4 SAW-TOPSIS"),
    "sant-kappa":     ("i",  "tabela de dados — Q2 by kappa"),
    "sant-depart":    ("iv", "tabela historica — departures"),
    "sens-zdti":      ("i",  "tabela de dados — SENS-ZDTI"),
}

# Refine: table rows (& separated) are always (i)
def classify(row):
    lineno = int(row["line"])
    ctx = row["context"]
    line = supp_lines[lineno - 1] if lineno <= len(supp_lines) else ""
    sec_label, sec_desc = get_section(lineno)

    # Table rows: & separator or \\ line ending
    if "&" in line and (line.count("&") >= 2 or re.search(r"\\\\", line)):
        return "i", f"tabela de dados — {sec_label}"

    # Default by section
    cat, note = SECTION_CATS.get(sec_label, ("?", f"nao classificado — {sec_label}"))
    return cat, note

# Apply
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
    for r in items[:10]:
        sec_label, sec_desc = get_section(r["line"])
        print(f"  L{r['line']:4s}  {r['literal']:8s}  [{sec_label}]  {r['context'][:50]}")
    if len(items) > 10:
        print(f"  ... and {len(items)-10} more")
    print()

# Count by section
print("By section:")
by_sec = Counter(get_section(r["line"])[0] for r in supp_rows)
for sec, n in sorted(by_sec.items()):
    _, desc = get_section(next(r["line"] for r in supp_rows if get_section(r["line"])[0] == sec))
    print(f"  {sec:20s}: {n:4d}  {desc}")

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
print(f"\nUpdated {CSV_OUT}")
