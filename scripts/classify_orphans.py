# -*- coding: utf-8 -*-
"""classify_orphans.py — Classify orphan macros for Ronda 3-3.

Resolves \\input recursively from main.tex and suppl_wrapper.tex,
extracts all macro uses (including transitive closure through \\newcommand
definitions), and classifies each orphan into one of four categories:

  (a) family-generated  — generator produces a whole family; only some used
  (b) script/check-only — read by verify_* or check_* scripts, not in text
  (c) legacy            — old value, superseded, or already in Forbidden list
  (d) unexplained       — no clear category

Output: results/orphans_classified.csv
        (columns: macro, value, source_tex, generator, category, justification)

Usage:
    uv run python scripts/classify_orphans.py

Output: results/orphans_classified.csv  (overwritten)
"""
import re
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).parent.parent
MANUSCRIPT = ROOT / "paper" / "manuscript"
PROVENANCE_CSV = ROOT / "results" / "macros_provenance.csv"
OUT_CSV = ROOT / "results" / "orphans_classified.csv"

SEP = "=" * 72

# ─────────────────────────────────────────────────────────────────────────────
# §0  Comment stripping
# ─────────────────────────────────────────────────────────────────────────────

def _strip_comments(text):
    """Remove LaTeX comments: % not preceded by backslash.
    \\% is an escaped percent (literal %), not a comment start.
    """
    return re.sub(r'(?<!\\)%[^\n]*', '', text)

# ─────────────────────────────────────────────────────────────────────────────
# §1  Resolve \input recursively
# ─────────────────────────────────────────────────────────────────────────────

_INPUT_RE = re.compile(r'\\(?:input|include)\{([^}]+)\}')


def _find_tex(rel, base_dir):
    """Try to find a .tex file: first relative to base_dir, then relative to ROOT."""
    for parent in (base_dir, ROOT):
        p = parent / rel
        if p.exists() and p.is_file():
            return p
        p2 = parent / (rel + ".tex")
        if p2.exists() and p2.is_file():
            return p2
    return None


def resolve_inputs(tex_path, visited=None):
    """Return list of all .tex files reachable from tex_path via \\input."""
    if visited is None:
        visited = set()
    tex_path = Path(tex_path)
    if not tex_path.exists():
        tex_path = tex_path.with_suffix(".tex")
    if not tex_path.exists() or str(tex_path.resolve()) in visited:
        return []
    visited.add(str(tex_path.resolve()))
    result = [tex_path]
    text = tex_path.read_text(encoding="utf-8", errors="replace")
    text_nc = _strip_comments(text)
    for m in _INPUT_RE.finditer(text_nc):
        rel = m.group(1).strip()
        candidate = _find_tex(rel, tex_path.parent)
        if candidate:
            result += resolve_inputs(candidate, visited)
    return result


# ─────────────────────────────────────────────────────────────────────────────
# §2  Extract macro uses from a set of .tex files
# ─────────────────────────────────────────────────────────────────────────────

# Match both upper and lower-case initial (e.g. \dmin, \kk, \ndraws)
_USE_RE = re.compile(r'\\([A-Za-z][A-Za-z0-9]+)')
_DEF_RE = re.compile(r'\\(?:re)?newcommand\{\\([A-Za-z0-9]+)\}\s*(?:\[\d+\])?\s*\{(.*)')

_BUILTINS = {
    "FloatBarrier", "LaTeX", "TeX", "BibTeX", "MakeUppercase",
    "Pr", "Re", "Im", "S", "P", "L", "O", "C", "N", "Z", "Q", "R",
    "T", "E", "F", "G", "H", "I", "J", "K", "M", "U", "V", "W", "X", "Y",
    "Delta", "Lambda", "Sigma", "Omega", "Gamma", "Theta", "Pi", "Phi",
    "Psi", "Xi", "Upsilon", "Alpha", "Beta",
    "Rightarrow", "Leftarrow", "Leftrightarrow", "Longrightarrow",
    "Longleftarrow", "Longleftrightarrow",
    "WriteBookmarks",
    "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9",
    "Aspace", "Sites",
    "CR", "lmax", "eqmargin", "devvec", "topsisexp", "siglevel",
    "wahp", "wsc", "wob", "wfr", "argmax",
    "Ncells", "Ncellsnet",
    # LaTeX generic commands
    "begin", "end", "item", "label", "ref", "cite", "citet", "citep",
    "citealt", "citeauthor", "citeyear", "footnote", "textbf", "textit",
    "emph", "text", "mathrm", "mathcal", "mathbb", "boldsymbol",
    "left", "right", "frac", "sum", "prod", "int", "lim", "max", "min",
    "sqrt", "hat", "bar", "vec", "tilde", "overline", "underline",
    "section", "subsection", "subsubsection", "paragraph", "caption",
    "eqref", "autoref", "pageref",
    "hline", "toprule", "midrule", "bottomrule", "cmidrule",
    "multirow", "multicolumn", "arraybackslash", "raggedright",
    "small", "footnotesize", "normalsize", "large", "Large",
    "centering", "noindent", "newline", "linebreak", "pagebreak",
    "vspace", "hspace", "quad", "qquad", "medskip", "bigskip",
    "includegraphics", "textwidth", "columnwidth", "linewidth",
    "newcommand", "renewcommand", "providecommand", "def",
    "usepackage", "documentclass", "input", "include",
    "bibitem", "bibliography", "bibliographystyle",
    "title", "author", "date", "maketitle", "tableofcontents",
    "appendix", "newtheorem", "theoremstyle",
    "setcounter", "addtocounter", "stepcounter",
    "color", "textcolor", "colorbox",
    "url", "href", "nolinkurl",
    "orcid", "ead", "credit", "affiliation", "cormark", "cortext",
    "tnotemark", "tnotetext", "shorttitle", "shortauthors",
    "externaldocument", "usetikzlibrary",
    "node", "draw", "fill", "path",
    "setlength", "emergencystretch",
    "sloppypar", "allowbreak", "notag",
    "sep", "tnoteref",
}

_PREAMBLE_MACROS = {
    "Ncells", "Ncellsnet", "CR", "lmax", "wahp", "wsc", "wob", "wfr",
    "argmax", "eqmargin", "devvec", "topsisexp", "siglevel", "Aspace", "Sites",
}


def extract_used_macros(tex_files):
    """Return set of macro names used in the given files (comment-stripped)."""
    used = set()
    for path in tex_files:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        text_nc = _strip_comments(text)
        for m in _USE_RE.finditer(text_nc):
            name = m.group(1)
            if name not in _BUILTINS and name not in _PREAMBLE_MACROS:
                used.add(name)
    return used


def extract_defined_macros_with_body(tex_files):
    """Return dict macro_name -> body_snippet for \\newcommand definitions."""
    defined = {}
    for path in tex_files:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        text_nc = _strip_comments(text)
        for m in _DEF_RE.finditer(text_nc):
            name = m.group(1)
            body = m.group(2)[:120]
            defined[name] = body
    return defined


# ─────────────────────────────────────────────────────────────────────────────
# §3  Transitive closure
# ─────────────────────────────────────────────────────────────────────────────

def transitive_used(direct_used, defined_bodies):
    used = set(direct_used)
    changed = True
    while changed:
        changed = False
        for name in list(used):
            body = defined_bodies.get(name, "")
            for m in _USE_RE.finditer(body):
                ref = m.group(1)
                if ref not in _BUILTINS and ref not in _PREAMBLE_MACROS and ref not in used:
                    used.add(ref)
                    changed = True
    return used


# ─────────────────────────────────────────────────────────────────────────────
# §4  Detect \csname usage
# ─────────────────────────────────────────────────────────────────────────────

_CSNAME_RE = re.compile(r'\\csname\s+([A-Za-z0-9]+)\\endcsname')


def extract_csname_macros(tex_files):
    csnames = set()
    for path in tex_files:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        text_nc = _strip_comments(text)
        for m in _CSNAME_RE.finditer(text_nc):
            csnames.add(m.group(1))
    return csnames


# ─────────────────────────────────────────────────────────────────────────────
# §5  Classify orphans
# ─────────────────────────────────────────────────────────────────────────────

_FAMILY_PATTERNS = [
    (re.compile(r'^Agg[A-Z].*(?:Hi|Lo)$'), "E7 kappa CI bound — generator produces full grid; only point estimates used in text"),
    (re.compile(r'^Norm.*(?:Hi|Lo)$'), "E7 kappa CI bound — generator produces full grid; only point estimates used in text"),
    (re.compile(r'^Asm.*(?:Hi|Lo)$'), "E7 kappa CI bound — generator produces full grid; only point estimates used in text"),
    (re.compile(r'^SAWmean.*'), "E7 kappa mean — generator produces full grid"),
    (re.compile(r'^TOPmean.*'), "E7 kappa mean — generator produces full grid"),
    (re.compile(r'^Interaction.*(?:Hi|Lo)$'), "E7 kappa CI bound — generator produces full grid"),
    (re.compile(r'^Esix.*(?:Logn|Beta|Unif|Zinf)$'), "E6 per-family macro — generator produces all 4 families; only pooled (All) used in text"),
    (re.compile(r'^EsixSens.*(?:Logn|Beta|Unif|Zinf)$'), "E6 sensitivity per-family — generator produces all 4 families"),
    (re.compile(r'^SantST.*'), "Santiago S-T macro — generator produces both branches; some not used in main text"),
    (re.compile(r'^SantSN.*'), "Santiago S-N macro — generator produces both branches; some not used in main text"),
    (re.compile(r'^SantKone.*'), "Santiago K1 macro — generator produces full grid"),
    (re.compile(r'^SantKtwo.*'), "Santiago K2 macro — generator produces full grid"),
    (re.compile(r'^SensZdti.*'), "SENS-ZDTI-DISTRIB macro — generator produces 8x7 grid; tab uses all but some may be unreferenced"),
    (re.compile(r'^Regr.*'), "Regret macro — generator produces full 8-cell table; only some cells cited in text"),
    (re.compile(r'^QtwoSE.*'), "Q2 standard error — generator produces full family; SE values not all used in text"),
    (re.compile(r'^Qtwo.*Kfifty.*'), "Q2 at kappa=50 — generator produces full family"),
    (re.compile(r'^Qthree.*'), "Q3 metric — generator produces full family; not all used in text"),
    (re.compile(r'^CondGap.*'), "Conditional gap — generator produces full family"),
    (re.compile(r'^FEight.*'), "F8 alignment matrix — generator produces 2x2x2 grid; some cells not used in text"),
    (re.compile(r'^Rho.*'), "Amplitude rho_j — generator produces all 11 criteria"),
    (re.compile(r'^DeltaL.*'), "Delta L-norm — generator produces full set"),
    (re.compile(r'^PermAbsDev.*'), "Perm absolute deviation — generator produces full set"),
    (re.compile(r'^NormK.*'), "Normalisation contrast at kappa level — generator produces full grid"),
    (re.compile(r'^AsmVec.*K.*'), "Assembly contrast at kappa level — generator produces full grid"),
    (re.compile(r'^AsmVecTOP.*'), "Assembly TOPSIS contrast — generator produces full family"),
    (re.compile(r'^AsmMM.*'), "Assembly min-max contrast — generator produces full family"),
    (re.compile(r'^NeffWithin.*'), "Neff within-kappa regression — generator produces full set"),
    (re.compile(r'^Qtwo.*Eone.*'), "E1 Q2 value — generator produces full 4-cell table"),
    (re.compile(r'^Regret.*Eone.*'), "E1 regret value — generator produces full 4-cell table"),
    (re.compile(r'^Eone.*'), "E1 result — generator produces full 4-cell table"),
    (re.compile(r'^EsixSens.*All$'), "E6 sensitivity pooled — generator produces full set"),
    (re.compile(r'^EsixP.*'), "E6 prediction result — generator produces full set"),
    (re.compile(r'^EsixSensP.*'), "E6 sensitivity prediction — generator produces full set"),
    (re.compile(r'^Fmm.*'), "Frontier size variant — generator produces full set"),
    (re.compile(r'^FA.*'), "Space-A frontier — generator produces full set"),
    (re.compile(r'^RawSens.*'), "Raw sensitivity macro — generator produces full family"),
    (re.compile(r'^AggStratum.*'), "Aggregation stratum — generator produces full family"),
    (re.compile(r'^AggContrast.*'), "Aggregation contrast variant — generator produces full family"),
    (re.compile(r'^AsmMain.*|^AsmThreecell.*|^AsmMMSAW.*'), "Assembly pooled contrast — generator produces full family"),
    (re.compile(r'^slope.*|^Slope.*'), "Regression slope — generator produces full set"),
    (re.compile(r'^.*KappaInf.*|^.*Kinf.*'), "Kappa-inf macro — generator produces full set"),
    # RV* family — tab:coding2x2 uses only some cells
    (re.compile(r'^RV.*'), "R-V cell macro — generator produces full 2x2 table; only some cells used in text"),
    # AggVecopt CI bounds — used in text but CI bounds not cited
    (re.compile(r'^AggVecopt.*'), "Aggregation vec×opt CI bound — generator produces full family"),
    # EfiveSlope CI bounds — used in text but CI bounds not cited
    (re.compile(r'^EfiveSlope.*'), "E5 slope CI bound — generator produces full family"),
    # RoneTwoGrd CI bounds — used in text but CI bounds not cited
    (re.compile(r'^RoneTwoGrd.*'), "R1-2 greedy CI bound — generator produces full family"),
    # SantBootSeedCI — metadata, not cited in text
    (re.compile(r'^SantBootSeed.*'), "Santiago bootstrap seed — metadata macro, not cited in text"),
    # FrontFracST — defined but not cited in text (only FrontFracFogo and FrontFracSN are)
    (re.compile(r'^FrontFrac.*'), "Frontier fraction — generator produces all three instances"),
]

_SCRIPT_ONLY_PATTERNS = [
    (re.compile(r'^Forbidden.*'), "In Forbidden list of check_consistency.py — used by checker, not in text"),
    (re.compile(r'^AsmVecSAWKfifty.*|^AsmVecTOPKfifty.*'), "Kappa=50 assembly — used in verify scripts"),
    # check_consistency.py AMP_CHECKS: reads and compares against amplitudes.json
    (re.compile(r'^TValphaTwo$'), "check_consistency.py AMP_CHECKS — compared against amplitudes.json TV_alpha2"),
    (re.compile(r'^TValphaTwoMM$'), "check_consistency.py AMP_CHECKS — compared against amplitudes.json TV_alpha2_mm"),
    (re.compile(r'^DeltaTValphaTwo$'), "check_consistency.py AMP_CHECKS — compared against amplitudes.json DeltaTV_alpha2"),
    # check_consistency.py §3: reads and compares AsmMM against (asm_SAW_mm + asm_TOPSIS_mm)/2
    (re.compile(r'^AsmMM$'), "check_consistency.py §3 — compared against (asm_SAW_mm + asm_TOPSIS_mm)/2"),
    # generate_macros_r1.py: asserts diff_opt_pp==0.0 and diff_grd_pp==11.8 against r1_bootstrap.csv
    (re.compile(r'^RoneOneOptDelta$'), "generate_macros_r1.py — asserted diff_opt_pp==0.0 against r1_bootstrap.csv"),
    (re.compile(r'^RoneTwoGrdDelta$'), "generate_macros_r1.py — asserted diff_grd_pp==11.8 against r1_bootstrap.csv"),
]

_LEGACY_NAMES = {
    "AggContrastPooled", "AggContrastPooledHi", "AggContrastPooledLo",
    "AggMMgrdCIhi", "AggMMgrdCIlo", "AggMMoptCIhi", "AggMMoptCIlo",
    "AggVecgrdCIhi", "AggVecgrdCIlo",
    "AggStratumMMgrdAbs", "AggStratumMMopt", "AggStratumVecgrd",
    "AspLeewardCount", "AspLeewardPct", "AspSpearmanP",
    "AspTopQuartile", "AspTopQuartileNonLee",
    "MechOnePredAdmiss", "MechOneShare",
    "MismatchRatioHi", "MismatchRatioLo",
    "NeffAHP", "NeffCrossover", "NeffMeanKthousand", "NeffMeanKtwentyfive",
    "NeffRegrN", "NeffRegrR", "NeffRegrSlopePP",
    # NormMainEffect: removed from macros.tex (no longer defined anywhere)
    "NormMainEffect",
    "QtwoInfSMiGre", "QtwoInfSMiOpt", "QtwoInfSVeGre", "QtwoInfSVeOpt",
    "QtwoInfTMiGre", "QtwoInfTMiOpt", "QtwoInfTVeGre", "QtwoInfTVeOpt",
    "RVprimeOptimal",
    "RegrDiffTOPSISmmGrdOpt", "RegrDiffTOPSISmmGrdOptHi", "RegrDiffTOPSISmmGrdOptLo",
    "RegrDiffTOPSISvec", "RegrDiffTOPSISvecHi", "RegrDiffTOPSISvecLo",
    # RoneOneOptDelta, RoneTwoGrdDelta: moved to (b) — compared by generate_macros_r1.py
    "RsqDropFrom", "RsqDropTo",
    "SAWgreedyContrast",
    "SEfive",
    "SxxPctVecFive",
    "TVWinvrj", "TVWrj", "TVWrw",
    # TValphaTwo, TValphaTwoMM, DeltaTValphaTwo: moved to (b) — compared by check_consistency.py
    # AsmMM: moved to (b) — compared by check_consistency.py
    "EsixNcells", "EsixNdraws",
    "FogoRefMeffCheck",
    "LossTabTVorder",
    "dffive", "pDropSum",
}


def classify_macro(name, prov_row):
    if name in _LEGACY_NAMES:
        return "c", "Legacy macro — superseded by current naming convention"
    for pat, just in _SCRIPT_ONLY_PATTERNS:
        if pat.match(name):
            return "b", just
    for pat, just in _FAMILY_PATTERNS:
        if pat.match(name):
            return "a", just
    return "d", ""


# ─────────────────────────────────────────────────────────────────────────────
# §6  Main
# ─────────────────────────────────────────────────────────────────────────────

print(SEP)
print("classify_orphans.py — Ronda 3-3")
print(SEP)

with PROVENANCE_CSV.open(encoding="utf-8") as f:
    provenance = {row["macro"]: row for row in csv.DictReader(f)}
print(f"\n  Loaded {len(provenance)} macro definitions from provenance CSV")

all_files = []
visited = set()
for root_tex in [MANUSCRIPT / "main.tex", MANUSCRIPT / "suppl_wrapper.tex"]:
    for f in resolve_inputs(root_tex, visited):
        if f not in all_files:
            all_files.append(f)

print(f"\n  Files resolved via \\input (recursive):")
for f in sorted(all_files):
    try:
        print(f"    {f.relative_to(ROOT)}")
    except ValueError:
        print(f"    {f}")
print(f"  Total: {len(all_files)} files")

direct_used = extract_used_macros(all_files)
print(f"\n  Direct macro uses: {len(direct_used)}")

defined_bodies = extract_defined_macros_with_body(all_files)
transitive = transitive_used(direct_used, defined_bodies)
newly_found = transitive - direct_used
print(f"  Transitive closure adds: {len(newly_found)} macros")

csnames = extract_csname_macros(all_files)
if csnames:
    print(f"\n  \\csname uses detected: {csnames}")
else:
    print(f"\n  No \\csname uses detected.")

defined_set = set(provenance.keys())
used_set = transitive
orphans = sorted(defined_set - used_set - _PREAMBLE_MACROS)
print(f"\n  Orphans after transitive closure: {len(orphans)} (was 414 before)")

# ── Negative tests ────────────────────────────────────────────────────────────
print(f"\n  Negative tests:")
test_macros = [
    ("QtwommGreedy",        "used in main.tex tab:tvorder"),
    ("SantSNAreaCabral",    "used in santiago.tex"),
    ("SensZdtiSAWmmGrdkCC", "used in supplementary.tex tab:sens-zdti"),
    ("dmin",                "used in main.tex (lowercase)"),
    ("ndraws",              "used in main.tex (lowercase)"),
    ("TVrnk",               "used in main.tex tab:tvorder"),
    ("Tset",                "used in main.tex"),
    ("RegrSAWmmGrd",        "used in main.tex tab:factorial"),
    ("RVstarGreedy",        "used in main.tex tab:coding2x2"),
    ("EfiveSlopeCIhi",      "used in main.tex Limitations"),
    ("RoneTwoGrdCIhi",      "used in main.tex sec:coding"),
]
all_pass = True
for m, note in test_macros:
    status = "PASS (not orphan)" if m not in orphans else "FAIL (false orphan!)"
    if "FAIL" in status:
        all_pass = False
    print(f"    \\{m}: {status}  [{note}]")
if not all_pass:
    print(f"\n  WARNING: some negative tests failed — scanner has false orphans")

# ── Classify ──────────────────────────────────────────────────────────────────
rows = []
counts = {"a": 0, "b": 0, "c": 0, "d": 0}
for name in orphans:
    prov = provenance.get(name, {})
    cat, just = classify_macro(name, prov)
    counts[cat] += 1
    rows.append({
        "macro": name,
        "value": prov.get("value", ""),
        "source_tex": prov.get("source_tex", ""),
        "generator": prov.get("generator", ""),
        "category": cat,
        "justification": just,
    })

print(f"\n  Classification counts:")
print(f"    (a) family-generated : {counts['a']}")
print(f"    (b) script/check-only: {counts['b']}")
print(f"    (c) legacy           : {counts['c']}")
print(f"    (d) unexplained      : {counts['d']}")

OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
with OUT_CSV.open("w", encoding="utf-8", newline="\n") as f:
    writer = csv.DictWriter(f, fieldnames=["macro", "value", "source_tex", "generator", "category", "justification"])
    writer.writeheader()
    writer.writerows(rows)
print(f"\n  Wrote: {OUT_CSV}")

for cat in ["a", "b", "c", "d"]:
    cat_rows = [r for r in rows if r["category"] == cat]
    print(f"\n  Category ({cat}) — first 20 of {len(cat_rows)}:")
    for r in cat_rows[:20]:
        print(f"    \\{r['macro']}  [{r['source_tex']}]  {r['justification'][:60]}")

print()
print(SEP)
print("DONE")
print(SEP)
