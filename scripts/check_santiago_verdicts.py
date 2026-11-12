# -*- coding: utf-8 -*-
"""check_santiago_verdicts.py — Verify macro verdicts match JSON and DEV-SANT coverage.

Two checks:
  §1  Macro verdicts in macros_santiago.tex match santiago_predictions_v2.json
  §2  Every DEV-SANT-*.md in corpus/deviations/ appears in supplementary.tex tab:sant-dev

Exit 0 = all pass.  Exit 1 = failures found.

Usage:
    uv run python scripts/check_santiago_verdicts.py
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent

# ─────────────────────────────────────────────────────────────────────────────
# §1  Verdict check: JSON → macros_santiago.tex
# ─────────────────────────────────────────────────────────────────────────────

JSON_PATH   = ROOT / "results" / "santiago" / "santiago_predictions_v2.json"
MACROS_PATH = ROOT / "results" / "santiago" / "macros_santiago.tex"

# Map prediction id → macro suffix pattern
# e.g. S1 → SantSTSoneResult / SantSNSoneResult
_PRED_TO_MACRO = {
    "S0":  ("SantSTSzeroResult",   "SantSNSzeroResult"),
    "S1":  ("SantSTSoneResult",    "SantSNSoneResult"),
    "S2":  ("SantSTStwoResult",    "SantSNStwoResult"),
    "S3a": ("SantSTSthreeaResult", "SantSNSthreeaResult"),
    "S3b": ("SantSTSthreebResult", "SantSNSthreebResult"),
    "S5":  ("SantSTSfiveResult",   "SantSNSfiveResult"),
    "S6":  ("SantSTSsixResult",    "SantSNSsixResult"),
    "S7a": ("SantSTSsvnaResult",   "SantSNSsvnaResult"),
    "S7b": ("SantSTSsvnbResult",   "SantSNSsvnbResult"),
}

def _load_json_verdicts():
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    out = {}
    for branch_key, branch_label in [("S-T", "ST"), ("S-N", "SN")]:
        for pred in data[branch_key]["predictions"]:
            pid = pred["prediction"]
            if pid in _PRED_TO_MACRO:
                out[(branch_label, pid)] = pred["result"]
    return out

def _load_macro_verdicts():
    text = MACROS_PATH.read_text(encoding="utf-8")
    # \newcommand{\MacroName}{VALUE}
    pat = re.compile(r"\\newcommand\{\\([A-Za-z]+Result)\}\{([^}]+)\}")
    return {m.group(1): m.group(2) for m in pat.finditer(text)}

def check_verdicts():
    fails = []
    json_v  = _load_json_verdicts()
    macro_v = _load_macro_verdicts()

    for (branch, pid), expected in json_v.items():
        st_macro, sn_macro = _PRED_TO_MACRO[pid]
        macro_name = st_macro if branch == "ST" else sn_macro
        got = macro_v.get(macro_name)
        if got is None:
            fails.append(f"  MISSING macro \\{macro_name}")
        elif got != expected:
            fails.append(f"  MISMATCH \\{macro_name}: macro={got!r}  json={expected!r}")

    return fails

# ─────────────────────────────────────────────────────────────────────────────
# §2  DEV-SANT coverage: corpus/deviations/ → supplementary.tex tab:sant-dev
# ─────────────────────────────────────────────────────────────────────────────

DEVIATIONS_DIR = ROOT / "corpus" / "deviations"
SUPPL_PATH     = ROOT / "paper" / "manuscript" / "supplementary.tex"

def check_dev_coverage():
    fails = []
    suppl = SUPPL_PATH.read_text(encoding="utf-8")

    dev_files = sorted(DEVIATIONS_DIR.glob("DEV-SANT-*.md"))
    for f in dev_files:
        dev_id = f.stem  # e.g. DEV-SANT-ZDTI-001
        if dev_id not in suppl:
            fails.append(f"  DEV-SANT not in tab:sant-dev: {dev_id}")

    return fails

# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

SEP = "=" * 72

def main():
    all_fails = []

    print(SEP)
    print("S1  Verdict check: JSON -> macros_santiago.tex")
    print(SEP)
    f1 = check_verdicts()
    if f1:
        for msg in f1:
            print(msg)
        all_fails.extend(f1)
    else:
        print("  OK — all verdicts match")

    print()
    print(SEP)
    print("S2  DEV-SANT coverage in supplementary.tex")
    print(SEP)
    f2 = check_dev_coverage()
    if f2:
        for msg in f2:
            print(msg)
        all_fails.extend(f2)
    else:
        print("  OK — all DEV-SANT-*.md covered in tab:sant-dev")

    print()
    print(SEP)
    if all_fails:
        print(f"SUMMARY — FAIL ({len(all_fails)} issue(s))")
        print(SEP)
        sys.exit(1)
    else:
        print("SUMMARY — PASS")
        print(SEP)
        sys.exit(0)

if __name__ == "__main__":
    main()
