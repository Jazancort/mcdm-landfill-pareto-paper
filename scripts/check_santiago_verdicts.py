# -*- coding: utf-8 -*-
"""check_santiago_verdicts.py — Verify macro verdicts match JSON and DEV-SANT coverage.

Two checks -> Three checks:
  §1  Macro verdicts in macros_santiago.tex match santiago_predictions_v2.json
  §2  Every DEV-SANT-*.md in corpus/deviations/ appears in supplementary.tex tab:sant-dev
  §3  Prediction testability flags match PRESPEC_SANTIAGO.md §6 gates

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
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    json_v = {}
    for branch_key, branch_label in [("S-T", "ST"), ("S-N", "SN")]:
        for pred in data[branch_key]["predictions"]:
            pid = pred["prediction"]
            if pid in _PRED_TO_MACRO:
                json_v[(branch_label, pid)] = pred["result"]
    macro_v = _load_macro_verdicts()

    for (branch, pid), expected in json_v.items():
        st_macro, sn_macro = _PRED_TO_MACRO[pid]
        macro_name = st_macro if branch == "ST" else sn_macro
        got = macro_v.get(macro_name)
        if got is None:
            fails.append(f"  MISSING macro \\{macro_name}")
        elif got != expected:
            fails.append(f"  MISMATCH \\{macro_name}: macro={got!r}  json={expected!r}")

    # K1..K4 verdicts derived from S0, S3a, S1 in santiago_predictions_v2.json + mc_*_e1.csv (k=inf)
    import csv as _csv
    import math as _math
    for branch_key, br in [("S-T", "ST"), ("S-N", "SN")]:
        preds = {p["prediction"]: p for p in data[branch_key]["predictions"]}
        e1_csv = ROOT / "results" / "santiago" / f"mc_{br}_e1.csv"
        e1b_inf_ok = False
        with e1_csv.open(encoding="utf-8") as _ef:
            for _row in _csv.DictReader(_ef):
                if _row.get("e1_cell") == "B" and _math.isinf(float(_row["kappa"])):
                    e1b_inf_ok = (int(float(_row["Q2_opt"])) == 1)
                    break
        k1_exp = preds["S0"]["result"]
        k2_inf_exp = "PASS" if e1b_inf_ok else "FAIL"
        k2_exp = "PASS" if (int(preds["S3a"]["E1B_opt_count_k200"]) == 500 and e1b_inf_ok) else "FAIL"
        kp = preds["S1"]["per_kappa"]
        min_hi = min(kp[k]["ci"][1] for k in kp)
        k3_exp = "CONFIRMED" if min_hi >= 0 else "NOT CONFIRMED"
        raw_ps = [kp[k]["p_one_sided"] for k in sorted(kp.keys())]
        m = len(raw_ps)
        order = sorted(range(m), key=lambda i: raw_ps[i])
        adj = [0.0] * m
        cummax = 0.0
        for rank, idx in enumerate(order):
            cummax = max(cummax, min(raw_ps[idx] * (m - rank), 1.0))
            adj[idx] = cummax
        k4_exp = "CONFIRMED" if min(adj) < 0.05 else "NOT CONFIRMED"
        for macro_name, exp in [
            (f"Sant{br}KoneResult", k1_exp),
            (f"Sant{br}KtwoResult", k2_exp),
            (f"Sant{br}KtwoInfResult", k2_inf_exp),
            (f"Sant{br}KthreeResult", k3_exp),
            (f"Sant{br}KfourResult", k4_exp),
        ]:
            got = macro_v.get(macro_name)
            if got is None:
                fails.append(f"  MISSING macro \\{macro_name}")
            elif got != exp:
                fails.append(f"  MISMATCH \\{macro_name}: macro={got!r}  expected={exp!r}")

    return fails

# ─────────────────────────────────────────────────────────────────────────────
# §2  DEV-SANT coverage: corpus/deviations/ → supplementary.tex tab:sant-dev
# ─────────────────────────────────────────────────────────────────────────────

DEVIATIONS_DIR = ROOT / "corpus" / "deviations"
SUPPL_PATH     = ROOT / "paper" / "manuscript" / "supplementary.tex"

DEV_TO_PUBLIC_ID = {
    "DEV-SANT-ZDTI-001": "Dev-1",
    "DEV-SANT-A5-001": "Dev-2",
    "DEV-SANT-A4-001": "Dev-3",
    "DEV-SANT-SPACING-001": "Dev-4",
    "DEV-SANT-S5-001": "Dev-5",
    "DEV-SANT-ORDER-001": "Dev-6",
    "DEV-SANT-GPU-001": "Dev-7",
    "DEV-SANT-KINF-001": "Dev-8",
    "DEV-SANT-TAG-001": "Dev-9",
    "DEV-SANT-TIMING-001": "Dev-10",
    "DEV-SANT-W0-001": "Dev-11",
    "DEV-SANT-E1-001": "Dev-12",
    "DEV-SANT-K5-001": "Dev-13",
    "DEV-SANT-EVALR-001": "Dev-14",
    "DEV-SANT-K6-001": "Dev-15",
    "DEV-SANT-SN-A6-001": "Dev-17",
    "DEV-SANT-SN-B2-001": "Dev-18",
    "DEV-SANT-SN-C5-001": "Dev-19",
    "DEV-SANT-SN-A5-001": "Dev-20",
    "DEV-SANT-R13-001": "Dev-21",
}


def check_dev_coverage():
    fails = []
    suppl = SUPPL_PATH.read_text(encoding="utf-8")

    dev_files = sorted(DEVIATIONS_DIR.glob("DEV-SANT-*.md"))
    for f in dev_files:
        dev_id = f.stem  # e.g. DEV-SANT-ZDTI-001
        pub_id = DEV_TO_PUBLIC_ID.get(dev_id, dev_id)
        if dev_id not in suppl and pub_id not in suppl:
            fails.append(f"  DEV-SANT not in tab:sant-dev: {dev_id} ({pub_id})")

    return fails

# ─────────────────────────────────────────────────────────────────────────────
# §3  PRESPEC_SANTIAGO.md §6 testability-gate verification
# ─────────────────────────────────────────────────────────────────────────────

PRESPEC_SANT_PATH = ROOT / "paper" / "docs" / "prespec" / "PRESPEC_SANTIAGO.md"


def _load_macro_floats():
    text = MACROS_PATH.read_text(encoding="utf-8")
    pat = re.compile(r"\\newcommand\{\\([A-Za-z0-9]+)\}\{([+-]?[0-9]+(?:\.[0-9]+)?)\}")
    return {m.group(1): float(m.group(2)) for m in pat.finditer(text)}


def check_prespec_testability_gates():
    fails = []
    if not PRESPEC_SANT_PATH.exists():
        return [f"  MISSING {PRESPEC_SANT_PATH}"]

    prespec = PRESPEC_SANT_PATH.read_text(encoding="utf-8")
    # Verify exact §6 table rows in PRESPEC_SANTIAGO.md match expected rules
    expected_rules = {
        "S1":  "TV(vec)",
        "S2":  "TV_W(vec)",
        "S3a": "TV_W(vec)",
        "S3b": "TV_W(vec)",
        "S5":  "point-mass share",
        "S6":  "TV_W(vec)",
        "S7a": "TV_B(vec)",
        "S7b": "TV_B(vec)",
    }
    for pid, required_tok in expected_rules.items():
        m = re.search(rf"^\|\s*{re.escape(pid)}\s*\|([^|\n]+)\|([^|\n]+)\|", prespec, re.M)
        if not m:
            fails.append(f"  PRESPEC §6 row missing for {pid}")
            continue
        gate_col = m.group(2)
        if required_tok not in gate_col:
            fails.append(f"  PRESPEC §6 {pid} expected gate containing {required_tok!r}, got {gate_col!r}")
        if pid in ("S3b", "S7b") and ("TV_W(vec)" not in gate_col or "TV_B(vec)" not in gate_col):
            fails.append(f"  PRESPEC §6 {pid} must require BOTH TV_W(vec) and TV_B(vec), got {gate_col!r}")

    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    mf = _load_macro_floats()
    tv_thresh = mf.get("SantTVBThresh", 0.05)
    pm_thresh = mf.get("SantSfiveThresh", 0.5)

    for branch_key, prefix in [("S-T", "SantST"), ("S-N", "SantSN")]:
        tv = mf[f"{prefix}TV"]
        tv_b = mf[f"{prefix}TVB"]
        tv_w = mf[f"{prefix}TVW"]
        pm = mf[f"{prefix}SfivePerm"]
        gate_pass = {
            "S1":  tv >= tv_thresh,
            "S2":  tv_w >= tv_thresh,
            "S3a": tv_w >= tv_thresh,
            "S3b": (tv_w >= tv_thresh) and (tv_b >= tv_thresh),
            "S5":  pm < pm_thresh,
            "S6":  tv_w >= tv_thresh,
            "S7a": tv_b >= tv_thresh,
            "S7b": (tv_b >= tv_thresh) and (tv_w >= tv_thresh),
        }
        for pred in data[branch_key]["predictions"]:
            pid = pred["prediction"]
            if pid not in gate_pass:
                continue
            exp_testable = gate_pass[pid]
            got_testable = bool(pred.get("testable", pred["result"] != "NOT TESTABLE"))
            if got_testable != exp_testable:
                fails.append(
                    f"  PRESPEC gate mismatch ({branch_key} {pid}): "
                    f"expected testable={exp_testable}, got {got_testable} (result={pred['result']!r})"
                )
            if (pred["result"] == "NOT TESTABLE") != (not exp_testable):
                fails.append(
                    f"  PRESPEC result mismatch ({branch_key} {pid}): "
                    f"expected NOT TESTABLE iff testable=False, got result={pred['result']!r}"
                )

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
    print("S3  PRESPEC_SANTIAGO.md §6 testability-gate verification")
    print(SEP)
    f3 = check_prespec_testability_gates()
    if f3:
        for msg in f3:
            print(msg)
        all_fails.extend(f3)
    else:
        print("  OK — all S1..S7b testability verdicts match PRESPEC_SANTIAGO.md §6 gates")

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
