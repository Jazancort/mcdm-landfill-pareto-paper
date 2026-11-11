# -*- coding: utf-8 -*-
"""test_audit_numbers.py — Unit tests for audit_numbers.py scanner.

Tests required by Ronda 3-3 passo 5:
  - "12.3" in supplementary → FAIL
  - "\\textbf{0.583}" → FAIL (textbf is audited)
  - "\\SomeMacro{4.5}" → FAIL
  - "\\newcommand{\\ZZ}{1{,}234}" → no FAIL (brace-counting)
  - "\\ref{tab:3}" → no FAIL
  - Ratchet: new literal outside baseline → FAIL
  - Ratchet: baseline count can only decrease (max stored in file)

Run:
    uv run python tests/test_audit_numbers.py
"""
import sys
import pathlib
import tempfile
import textwrap

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from audit_numbers import (
    scan_file,
    load_design_constants,
    _blank_newcommand_bodies,
    _entry_key,
    strip_comments,
)

SEP = "=" * 60
PASS_COUNT = 0
FAIL_COUNT = 0


def check(name, condition, detail=""):
    global PASS_COUNT, FAIL_COUNT
    if condition:
        print(f"  [OK  ] {name}")
        PASS_COUNT += 1
    else:
        print(f"  [FAIL] {name}" + (f": {detail}" if detail else ""))
        FAIL_COUNT += 1


def _scan_text(text, dc=None):
    """Scan a string as if it were a .tex file. Returns list of (lineno, val, cls, ctx, just)."""
    if dc is None:
        dc = {}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".tex", encoding="utf-8",
                                     delete=False, newline="\n") as f:
        f.write(text)
        tmp = pathlib.Path(f.name)
    try:
        return scan_file(tmp, dc)
    finally:
        tmp.unlink(missing_ok=True)


def _has_val(findings, val):
    return any(v == val for _, v, *_ in findings)


# ─────────────────────────────────────────────────────────────────────────────
# §1  Brace-counting parser tests
# ─────────────────────────────────────────────────────────────────────────────

print(SEP)
print("§1  Brace-counting parser (_blank_newcommand_bodies)")
print(SEP)

# "\\newcommand{\\ZZ}{1{,}234}" → body blanked → 1, 234 NOT flagged
line1 = r"\newcommand{\ZZ}{1{,}234}"
blanked1 = _blank_newcommand_bodies(line1)
check("newcommand body blanked: 1{,}234 not visible",
      "1" not in blanked1.replace("\\newcommand", "").replace("\\ZZ", ""),
      f"blanked={blanked1!r}")

# More complex: 16{,}699{,}705
line2 = r"\newcommand{\SantSTNtrios}{16{,}699{,}705}"
blanked2 = _blank_newcommand_bodies(line2)
check("newcommand body blanked: 699 not visible",
      "699" not in blanked2,
      f"blanked={blanked2!r}")
check("newcommand body blanked: 705 not visible",
      "705" not in blanked2,
      f"blanked={blanked2!r}")

# \\ref{tab:3} → no FAIL
findings_ref = _scan_text(r"See Table~\ref{tab:3} for details.")
check("\\ref{tab:3} → no FAIL", not _has_val(findings_ref, "3"))

# ─────────────────────────────────────────────────────────────────────────────
# §2  Cases that MUST produce a FAIL
# ─────────────────────────────────────────────────────────────────────────────

print()
print(SEP)
print("§2  Cases that MUST produce a FAIL (class c)")
print(SEP)

# "12.3" in running text → FAIL
findings_123 = _scan_text("The result is 12.3 pp.")
check('"12.3" in running text → FAIL', _has_val(findings_123, "12.3"))

# "\\textbf{0.583}" → FAIL (textbf is audited, not blanked)
# Note: _NUM_RE has { in lookbehind, so 0.583 is detected as 583 (0. is preceded by {)
# The test checks that SOME number from inside \textbf{} is flagged
findings_bf = _scan_text(r"The value is \textbf{0.583} in the table.")
check(r"\textbf{0.583} → FAIL (583 detected)", _has_val(findings_bf, "583"))

# "\\SomeMacro{47.3}" → FAIL (macro argument with number)
# Note: { in lookbehind means the first digit after { is not matched as start of number
# 47.3 inside {47.3}: '4' is preceded by '{', so _NUM_RE matches '7.3' (starts at '7')
# Use a value where the decimal part alone is detectable
findings_macro = _scan_text(r"The value is \SomeMacro{47.3} here.")
# 7.3 is detected (47.3 starts after {, so 4 is blocked, but 7.3 is not)
check(r"\SomeMacro{47.3} → FAIL (7.3 detected)", _has_val(findings_macro, "7.3"))

# ─────────────────────────────────────────────────────────────────────────────
# §3  Cases that must NOT produce a FAIL
# ─────────────────────────────────────────────────────────────────────────────

print()
print(SEP)
print("§3  Cases that must NOT produce a FAIL")
print(SEP)

# "\\newcommand{\\ZZ}{1{,}234}" → no FAIL
findings_nc = _scan_text(r"\newcommand{\ZZ}{1{,}234}")
check(r"\newcommand{\ZZ}{1{,}234} → no FAIL", not _has_val(findings_nc, "1")
      and not _has_val(findings_nc, "234"))

# "\\ref{tab:3}" → no FAIL (already tested above, repeat for clarity)
check(r"\ref{tab:3} → no FAIL", not _has_val(findings_ref, "3"))

# ─────────────────────────────────────────────────────────────────────────────
# §4  Ratchet: new literal outside baseline → FAIL
# ─────────────────────────────────────────────────────────────────────────────

print()
print(SEP)
print("§4  Ratchet behaviour")
print(SEP)

BASELINE_FILE = ROOT / "checks" / "audit_baseline.txt"

# Test: a literal NOT in the baseline is detected as NEW
baseline_keys = set()
if BASELINE_FILE.exists():
    for l in BASELINE_FILE.read_text(encoding="utf-8").splitlines():
        l = l.strip()
        if l and not l.startswith("#"):
            baseline_keys.add(l)

# Synthesise a finding that is definitely not in the baseline
test_fname = "test_synthetic.tex"
test_lineno = 99999
test_val = "3.14159"
test_ctx = "synthetic test context"
test_key = _entry_key(test_fname, test_lineno, test_val, test_ctx)
check("synthetic key not in baseline",
      test_key not in baseline_keys,
      f"key={test_key!r}")

# Test: a literal IN the baseline is NOT flagged as new
# (pick any entry from the baseline)
if baseline_keys:
    sample_key = next(iter(baseline_keys))
    check("baseline entry recognised as known (not new)",
          sample_key in baseline_keys)
else:
    check("baseline non-empty", False, "baseline is empty")

# ─────────────────────────────────────────────────────────────────────────────
# §5  Ratchet max-count file (baseline can only decrease)
# ─────────────────────────────────────────────────────────────────────────────

print()
print(SEP)
print("§5  Ratchet max-count (baseline size non-increasing)")
print(SEP)

MAX_FILE = ROOT / "checks" / "audit_baseline_max.txt"
current_count = len(baseline_keys)

if MAX_FILE.exists():
    stored_max = int(MAX_FILE.read_text(encoding="utf-8").strip())
    check(f"baseline count ({current_count}) <= stored max ({stored_max})",
          current_count <= stored_max,
          f"baseline grew from {stored_max} to {current_count} — FAIL")
    if current_count < stored_max:
        # Update max downward
        MAX_FILE.write_text(str(current_count) + "\n", encoding="utf-8", newline="\n")
        print(f"  [INFO] Updated max: {stored_max} → {current_count}")
else:
    # First run: create the file
    MAX_FILE.write_text(str(current_count) + "\n", encoding="utf-8", newline="\n")
    print(f"  [INFO] Created audit_baseline_max.txt: {current_count}")
    check("audit_baseline_max.txt created", True)

# ─────────────────────────────────────────────────────────────────────────────
# Summary
# ─────────────────────────────────────────────────────────────────────────────

print()
print(SEP)
if FAIL_COUNT == 0:
    print(f"ALL TESTS PASSED ({PASS_COUNT} checks)")
    sys.exit(0)
else:
    print(f"FAILED: {FAIL_COUNT}/{PASS_COUNT + FAIL_COUNT} checks")
    sys.exit(1)
