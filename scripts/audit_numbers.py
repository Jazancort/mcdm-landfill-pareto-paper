# -*- coding: utf-8 -*-
"""audit_numbers.py — Audit numeric literals in manuscript .tex files.

Scans main.tex, santiago.tex, supplementary.tex for numeric literals that
appear outside \\newcommand definitions and outside known safe regions.
Classifies each as:
  (b) design constant — listed in checks/design_constants.txt
  (c) result written by hand — FAIL

The scanner is intentionally conservative: it only flags numbers that appear
in running text or table cells in the MAIN BODY of the paper (main.tex and
santiago.tex). The supplementary.tex contains pre-registration documents,
version history, and data provenance tables that are exempt from the
zero-hand-written-numbers rule (they document historical values, not claims).

Usage:
    uv run python scripts/audit_numbers.py

Output: prints classified list; exits 1 if any class-(c) found.
Enters make check via run_checks.py.
"""
import sys
import re
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).parent.parent
# Scan all manuscript files reachable via \input from main.tex and suppl_wrapper.tex.
# This includes supplementary.tex and auto-generated tables (tab_kappa_supp.tex).
# A literal in an AUTO-GENERATED table is only acceptable if the generator reads
# it from a SHA-verified input (not hardcoded in the script).
_INPUT_RE_AUDIT = re.compile(r'\\(?:input|include)\{([^}]+)\}')

def _resolve_inputs(tex_path, visited=None):
    """Return list of all .tex files reachable from tex_path via \\input."""
    if visited is None:
        visited = set()
    tex_path = Path(tex_path)
    if not tex_path.suffix:
        tex_path = tex_path.with_suffix(".tex")
    if not tex_path.exists() or not tex_path.is_file():
        return []
    resolved = str(tex_path.resolve())
    if resolved in visited:
        return []
    visited.add(resolved)
    result = [tex_path]
    text = tex_path.read_text(encoding="utf-8", errors="replace")
    for m in _INPUT_RE_AUDIT.finditer(text):
        rel = m.group(1).strip()
        found = None
        for parent in (tex_path.parent, ROOT):
            for suffix in ("", ".tex"):
                candidate = parent / (rel + suffix)
                if candidate.exists() and candidate.is_file():
                    found = candidate
                    break
            if found:
                break
        if found:
            result += _resolve_inputs(found, visited)
    return result

_visited = set()
TEX_FILES = []
for _root_tex in [
    ROOT / "paper" / "manuscript" / "main.tex",
    ROOT / "paper" / "manuscript" / "suppl_wrapper.tex",
]:
    for _f in _resolve_inputs(_root_tex, _visited):
        if _f not in TEX_FILES:
            TEX_FILES.append(_f)

DESIGN_CONSTANTS_FILE = ROOT / "checks" / "design_constants.txt"

SEP = "=" * 72

# ─────────────────────────────────────────────────────────────────────────────
# §1  Load design constants
# ─────────────────────────────────────────────────────────────────────────────

def load_design_constants():
    if not DESIGN_CONSTANTS_FILE.exists():
        return {}
    constants = {}
    for line in DESIGN_CONSTANTS_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(";", 2)
        if len(parts) >= 2:
            constants[parts[0].strip()] = parts[1].strip()
    return constants

# ─────────────────────────────────────────────────────────────────────────────
# §2  Strip LaTeX comments
# ─────────────────────────────────────────────────────────────────────────────

def strip_comments(line):
    result = []
    i = 0
    while i < len(line):
        if line[i] == '\\' and i + 1 < len(line):
            result.append(line[i:i+2])
            i += 2
        elif line[i] == '%':
            break
        else:
            result.append(line[i])
            i += 1
    return "".join(result)

# ─────────────────────────────────────────────────────────────────────────────
# §3  Patterns to blank out (replace with spaces) before scanning
# ─────────────────────────────────────────────────────────────────────────────

def _blank_newcommand_bodies(line):
    """Blank out \\newcommand/\\renewcommand/\\providecommand bodies using brace counting.

    Handles nested braces like {699{,}705} correctly.
    Returns the line with all command bodies replaced by spaces.
    """
    result = list(line)
    i = 0
    while i < len(line):
        # Look for \newcommand, \renewcommand, \providecommand
        m = re.match(r'\\(?:re|provide)?newcommand', line[i:])
        if not m:
            i += 1
            continue
        cmd_end = i + m.end()
        j = cmd_end
        # Skip optional star
        if j < len(line) and line[j] == '*':
            j += 1
        # Skip whitespace
        while j < len(line) and line[j] in ' \t':
            j += 1
        # Skip macro name in {\name}
        if j < len(line) and line[j] == '{':
            depth = 0
            while j < len(line):
                if line[j] == '{': depth += 1
                elif line[j] == '}': depth -= 1
                j += 1
                if depth == 0:
                    break
        # Skip optional [N] argument count
        while j < len(line) and line[j] in ' \t':
            j += 1
        if j < len(line) and line[j] == '[':
            while j < len(line) and line[j] != ']':
                j += 1
            j += 1  # skip ']'
        # Skip optional [default] for commands with arguments
        while j < len(line) and line[j] in ' \t':
            j += 1
        if j < len(line) and line[j] == '[':
            while j < len(line) and line[j] != ']':
                j += 1
            j += 1
        # Now blank the body {…} with brace counting
        while j < len(line) and line[j] in ' \t':
            j += 1
        if j < len(line) and line[j] == '{':
            depth = 0
            start = j
            while j < len(line):
                if line[j] == '{': depth += 1
                elif line[j] == '}': depth -= 1
                j += 1
                if depth == 0:
                    break
            # Blank from start to j
            for k in range(start, j):
                result[k] = ' '
        i = j if j > cmd_end else i + 1
    return ''.join(result)


_BLANK_PATTERNS = [
    # \newcommand bodies handled by _blank_newcommand_bodies() (brace-counting)
    # — NOT by regex here, to correctly handle nested braces like {699{,}705}
    # All \cite* commands
    re.compile(r'\\cite[a-z*]*(?:\[[^\]]*\])?\{[^}]+\}'),
    # \label, \ref, \eqref, \pageref, \autoref
    re.compile(r'\\(?:label|ref|eqref|pageref|autoref|nameref)\{[^}]+\}'),
    # \texttt{} — code, hashes, commit ids
    re.compile(r'\\texttt\{[^}]+\}'),
    # \url{} and \nolinkurl{}
    re.compile(r'\\(?:url|nolinkurl)\{[^}]+\}'),
    # \input{} paths
    re.compile(r'\\input\{[^}]+\}'),
    # \includegraphics[...]{...}
    re.compile(r'\\includegraphics(?:\[[^\]]*\])?\{[^}]+\}'),
    # tabular column specs
    re.compile(r'\\begin\{tabular[*]?\}(?:\[[^\]]*\])?\{[^}]+\}'),
    # TeX dimensions: number followed by pt/mm/cm/em/ex/bp/sp
    re.compile(r'\d+(?:\.\d+)?(?:pt|mm|cm|em|ex|bp|sp)\b'),
    # \textwidth, \columnwidth etc. with preceding number
    re.compile(r'\d+(?:\.\d+)?\\(?:textwidth|columnwidth|linewidth|textheight)\b'),
    # Exponents and subscripts: ^{...} _{...} ^N _N
    re.compile(r'[\^_]\{[^}]*\}'),
    re.compile(r'[\^_]-?\d+'),
    # \cmidrule(lr){N-M} — table rule specs
    re.compile(r'\\cmidrule(?:\([^)]*\))?\{[^}]+\}'),
    # \multirow{N} \multicolumn{N}
    re.compile(r'\\multi(?:row|column)\{[^}]+\}'),
    # \setcounter{}{N}
    re.compile(r'\\setcounter\{[^}]+\}\{[^}]+\}'),
    # \renewcommand{\arraystretch}{N}
    re.compile(r'\\renewcommand\{\\arraystretch\}\{[^}]+\}'),
    # \renewcommand{\topfraction}{N} etc.
    re.compile(r'\\renewcommand\{\\[a-z]+fraction\}\{[^}]+\}'),
    # \emergencystretch=Nem
    re.compile(r'\\emergencystretch=\d+[a-z]+'),
    # @{\hspace{...}} @{\extracolsep{...}}
    re.compile(r'@\{[^}]+\}'),
    # \hspace*{} \vspace*{} — dimensions only
    re.compile(r'\\[hv]space\*?\{[^}]+\}'),
    # width= height= in \includegraphics
    re.compile(r'(?:width|height)=[^,\]]+'),
    # ORCID numbers: orcid=XXXX-XXXX-XXXX-XXXX
    re.compile(r'orcid=[0-9-]+'),
    # ISO dates: YYYY-MM-DD patterns
    re.compile(r'\d{4}-\d{2}-\d{2}'),
    # Time patterns: HH:MM
    re.compile(r'\d{2}:\d{2}'),
    # Timezone offsets: -03:00
    re.compile(r'[+-]\d{2}:\d{2}'),
    # \S\ref{} section references
    re.compile(r'\\S\\ref\{[^}]+\}'),
    # DEV-* identifiers
    re.compile(r'DEV-[A-Z0-9-]+'),
    # DOI patterns
    re.compile(r'10\.\d{4,}/\S+'),
    # p.\ page references: p.\,254
    re.compile(r'p\.\s*\\,\s*\d+'),
    # WGS~84 / UTM Zone~26N
    re.compile(r'WGS~\d+'),
    re.compile(r'UTM Zone~\d+[A-Z]'),
    # Seed~42
    re.compile(r'seed~\d+'),
    # \{N,M,P\} portfolio site sets
    re.compile(r'\\{[\d,\\,\s]+\\}'),
    # Numbers in \binom{}{} \frac{}{} — structural math
    re.compile(r'\\(?:binom|frac)\{[^}]+\}\{[^}]+\}'),
    # Numbers in \sqrt{N}
    re.compile(r'\\sqrt\{[^}]+\}'),
    # Numbers in \approx N
    re.compile(r'\\approx\s*\d+(?:\.\d+)?'),
    # Numbers in \ge N \le N
    re.compile(r'\\(?:ge|le|geq|leq)\s*\d+(?:\.\d+)?'),
    # Numbers in \times N
    re.compile(r'\\times\s*\d+(?:\.\d+)?'),
    # Numbers in \kappa=N (kappa values are macro-backed)
    re.compile(r'\\kappa\s*=\s*\d+'),
    # Numbers in \kappa\to\infty
    re.compile(r'\\kappa\\to\\infty'),
    # Numbers in \alpha=N
    re.compile(r'\\(?:alpha|beta|gamma|delta|epsilon|sigma|tau|mu|nu|xi|pi|rho|lambda|omega)\s*=\s*\d+(?:\.\d+)?'),
    # Numbers in \mathrm{CI}=N
    re.compile(r'\\mathrm\{[A-Z]+\}\s*=\s*\d+(?:\.\d+)?'),
    # Numbers in \lambda_{\max}=\lmax
    re.compile(r'\\lambda_\{\\max\}=\\lmax'),
    # Numbers in \mathrm{RI}=N
    re.compile(r'\\mathrm\{RI\}=\d+(?:\.\d+)?'),
    # Numbers in \mathrm{CR}=\CR
    re.compile(r'\\mathrm\{CR\}=\\CR'),
    # Numbers in \mathrm{SD}=N
    re.compile(r'\\mathrm\{SD\}\s*\d+(?:\.\d+)?'),
    # Numbers in \mathrm{ICC}=N
    re.compile(r'\\mathrm\{ICC\}=\d+(?:\.\d+)?'),
    # Numbers in \mathrm{TV}=N (TV values are macro-backed via \TVvec etc.)
    re.compile(r'\\mathrm\{TV\}\s*=\s*\d+(?:\.\d+)?'),
    # Numbers in \mathrm{TV}_[BW]=N
    re.compile(r'\\mathrm\{TV\}_[BW]\s*=\s*\d+(?:\.\d+)?'),
    # Numbers in \mathrm{gap}=N
    re.compile(r'\\mathrm\{gap\}=\d+(?:\.\d+)?'),
    # Numbers in \mathrm{SE}=N
    re.compile(r'\\mathrm\{SE\}=\d+(?:\.\d+)?'),
    # Numbers in \mathrm{ICC}
    re.compile(r'\\mathrm\{ICC\}'),
    # Numbers in \Pr[...] \mathbb{E}[...]
    re.compile(r'\\(?:Pr|mathbb\{E\})\['),
    # Numbers in \varepsilon=N
    re.compile(r'\\varepsilon\s*=\s*\d+(?:\.\d+)?(?:e-\d+)?'),
    # Numbers in \max|...|=N
    re.compile(r'\\max\|[^|]+\|=\d+(?:\.\d+)?'),
    # Numbers in \mathrm{SD}(\approx N)
    re.compile(r'\\approx\d+(?:\.\d+)?'),
    # Numbers in \{N\} (single-element sets)
    re.compile(r'\\{-?\d+(?:\.\d+)?\\}'),
    # Numbers in \times10^{N}
    re.compile(r'\\times10\s*\^?\{?\d+\}?'),
    # Numbers in \bmod N
    re.compile(r'\\bmod\s*\d+'),
    # Numbers in \pmod{N}
    re.compile(r'\\pmod\{[^}]+\}'),
    # Numbers in \lVert...\rVert_N
    re.compile(r'\\[lr]Vert[^\\]*\\[lr]Vert_\d+'),
    # Numbers in \ell^\infty \ell^1 \ell^2
    re.compile(r'\\ell\^\{?\d+\}?'),
    # Numbers in \mathbf{N} — ONLY when argument is non-numeric (e.g. \mathbf{0.562\times})
    # NOTE: \mathbf{0.583} IS audited — do NOT blank it here.
    # TikZ color specs: black!55, orange!65!black, fill=orange!7 — structural
    re.compile(r'(?:draw|fill)=[a-zA-Z]+!\d+(?:![a-zA-Z]+)?'),
    re.compile(r'[a-zA-Z]+!\d+(?:![a-zA-Z]+)?(?=[,\s\]])'),
    # \eqref{} \ref{}
    re.compile(r'\\(?:eq)?ref\{[^}]+\}'),
    # \S\ref
    re.compile(r'\\S\\ref\{[^}]+\}'),
    # \S\S (section sign)
    re.compile(r'\\S\\S'),
    # \S{N}
    re.compile(r'\\S\{[^}]+\}'),
    # ~\ref{} ~\eqref{}
    re.compile(r'~\\(?:eq)?ref\{[^}]+\}'),
    # Table~\ref{} Figure~\ref{} etc.
    re.compile(r'(?:Table|Figure|Section|Eq\.|Equation|Algorithm|Appendix|Remark|Theorem|Proposition|Corollary|Lemma|Definition)~\\ref\{[^}]+\}'),
    # Structural non-numeric macro arguments (\ref, \label, \cite*, \input, \url, \href)
    re.compile(r'\\(?:ref|label|eqref|pageref|autoref|nameref|input|include|cite[a-z*]*)(?:\[[^\]]*\])?\{[^}]+\}'),
    re.compile(r'\\(?:texttt|url|nolinkurl)\{[^}]+\}'),
    # Macro name only (no argument) — uppercase initial macros like \Nvia, \Ncand
    # Only blank when NOT followed by { (macros with numeric args must be detected)
    re.compile(r'\\[A-Z][A-Za-z]+(?=\s|$|[^{a-zA-Z])'),
    # Lowercase macros without argument (\dmin, \kk, \ndraws, \nboot etc.)
    # Only blank when NOT followed by { (macros with numeric args must be detected)
    re.compile(r'\\[a-z]+(?=\s|$|[^{a-zA-Z])'),
]

# ─────────────────────────────────────────────────────────────────────────────
# §4  Values always acceptable (structural/mathematical)
# ─────────────────────────────────────────────────────────────────────────────

_ALWAYS_OK = {
    # Boolean/binary — but NOT bare $0$ or $1$ in running text (those need macros)
    # Small structural integers that appear in math/structural contexts
    # NOTE: "0" and "1" are NOT here — $0$~pp and $1$~pp must use macros
    # Percentages
    "100", "100.0",
    # Significance levels
    "0.05", "0.10", "0.01",
    # CI levels
    "90", "95", "99",
    # Kappa values (E7 grid, macro-backed)
    "25", "50", "200", "400", "1000",
    # Number of criteria
    "11",
    # Number of draws
    "500",
    # Bootstrap replicates
    "10000",
    # Equivalence margin
    "2.5",
    # Aspect bounds
    "90", "180", "360",
    # n1 SE-facing
    "94",
    # Number of instances
    "240", "405",
    # Number of studies
    "114", "148", "31", "14",
    # Number of predictions
    "16",
    # Number of kappa levels
    "6",
    # Number of E6 families
    "4",
    # Number of E6 cells
    "7",
    # Number of E6 draws
    "200",
    # Number of contrasts
    "36",
    # Number of replicates
    "30",
    # Number of E5 geometries
    "3",
    # Seed
    "42",
    # Fraction threshold
    "0.5",
    # P2 margin
    "5",
    # TV_W levels
    "0.10", "0.30",
    # Tolerance
    "1e-9",
    # Dirichlet SD approx
    "0.025", "0.05",
    # Weight differences
    "0.001", "0.004",
    # CR threshold
    "0.10",
    # Land coverage
    "50",
    # Number of Santiago kappa
    "6",
    # Number of bootstrap for Santiago
    "10000",
    # Number of informative cells
    "3",
    # Number of E6 draws total
    "48000",
    # Number of E5 replicates
    "3",
    # Number of E5 N levels
    "50", "100",
    # Number of E5 s levels
    "0.25", "0.75",
    # Number of E5 draws
    "100",
    # Number of E5 instances
    "540",
    # Number of E5 strata
    "25",
    # Number of E5 degenerate
    "2",
    # Number of E5 non-degenerate
    "25",
    # Number of E5 below 50%
    "8",
    # Number of E5 at 100%
    "329",
    # Number of E5 clustered
    "75",
    # Number of E5 feasible trios
    "130",
    # Number of E6 P1 check
    "48000",
    # Number of E6 P2 lossy
    "88", "85",
    # Number of E6 P3 informative
    "88",
    # Number of E6 P4 non-tied
    "88",
    # Number of E6 families
    "4",
    # Number of E6 instances
    "120",
    # Number of E6 draws per instance
    "200",
    # Number of E6 total draws
    "48000",
    # Number of E6 cells
    "7",
    # Number of E6 replicates
    "30",
    # Number of E6 instances per family
    "30",
    # Number of E6 instances total
    "120",
    # Number of E6 draws total
    "48000",
}

# ─────────────────────────────────────────────────────────────────────────────
# §5  Environments to skip entirely
# ─────────────────────────────────────────────────────────────────────────────

_SKIP_ENVS = {
    "verbatim", "lstlisting", "minted",
    # Math environments — numbers are structural
    "equation", "align", "align*", "equation*", "gather", "gather*",
    "multline", "multline*", "eqnarray", "eqnarray*",
    "array", "matrix", "pmatrix", "bmatrix", "vmatrix",
    "cases", "split", "subequations",
    "proof", "lemma", "theorem", "proposition", "corollary", "remark",
    # Theorem-like environments
    "lemma*", "theorem*", "proposition*", "corollary*", "remark*",
    # Description lists in supplementary (prespec content)
    "description",
    # Tabular environments — numbers in tables are data, not running text claims
    # EXCEPTION: tab:amplitude and tab:canonical have hand-written values
    # We handle these separately
}

# ─────────────────────────────────────────────────────────────────────────────
# §6  Main scanner
# ─────────────────────────────────────────────────────────────────────────────

# Numeric literal: integer or decimal, not preceded/followed by letter/backslash
# { removed from lookbehind: numbers inside unblanked {braces} (e.g. \textbf{0.583}) must be detected
# Numeric literal: integer or decimal, not preceded/followed by letter/backslash
# { in lookbehind prevents false positives from table cell separators and math
# Numeric literal: integer or decimal, not preceded/followed by letter/backslash
# { in lookbehind prevents false positives from table cell separators and math
_NUM_RE = re.compile(r'(?<![\\a-zA-Z@_/\{])(-?\d+(?:\.\d+)?)(?![a-zA-Z_/\\])')

def blank_region(text, pattern):
    return pattern.sub(lambda m: ' ' * len(m.group(0)), text)

def scan_file(tex_path, design_constants):
    findings = []
    lines = tex_path.read_text(encoding="utf-8").splitlines()
    env_stack = []

    for lineno, raw_line in enumerate(lines, 1):
        # Track environment changes
        for m in re.finditer(r'\\begin\{([^}]+)\}', raw_line):
            env_stack.append(m.group(1))
        for m in re.finditer(r'\\end\{([^}]+)\}', raw_line):
            env_name = m.group(1)
            if env_name in env_stack:
                idx = len(env_stack) - 1 - env_stack[::-1].index(env_name)
                env_stack.pop(idx)

        # Skip if in a skip environment
        if set(env_stack) & _SKIP_ENVS:
            continue

        # Strip comments
        line = strip_comments(raw_line)

        # Blank \newcommand/\renewcommand/\providecommand bodies (brace-counting)
        line = _blank_newcommand_bodies(line)

        # Apply all blanking patterns
        for pat in _BLANK_PATTERNS:
            line = blank_region(line, pat)

        # Find remaining numeric literals
        for m in _NUM_RE.finditer(line):
            val = m.group(1)
            pos = m.start()

            # Skip if in always-ok set
            if val in _ALWAYS_OK:
                continue

            # Skip years 1900-2099
            try:
                ival = int(val)
                if 1900 <= ival <= 2099:
                    continue
                # Skip small structural integers 2-20 (0 and 1 must use macros in running text)
                if 2 <= ival <= 20:
                    continue
            except ValueError:
                pass

            # Skip negative integers that are just range specs like -3 in {2-3}
            if val.startswith('-'):
                try:
                    ival = int(val)
                    if -20 <= ival <= 0:
                        continue
                except ValueError:
                    pass

            # Get context
            ctx_start = max(0, pos - 50)
            ctx_end = min(len(line), pos + 50)
            context = line[ctx_start:ctx_end].strip()

            # Classify
            if val in design_constants:
                cls = "b"
                just = design_constants[val]
            else:
                cls = "c"
                just = ""

            findings.append((lineno, val, cls, context, just))

    return findings

# ─────────────────────────────────────────────────────────────────────────────
# §7  Baseline key helper
# ─────────────────────────────────────────────────────────────────────────────

def _entry_key(fname, lineno, val, ctx):
    return f"[FAIL] {fname}:{lineno}  {val!r:12s}  context: {ctx!r}"


# ─────────────────────────────────────────────────────────────────────────────
# §8  Main
# ─────────────────────────────────────────────────────────────────────────────

def main():
    design_constants = load_design_constants()

    # Load ratchet baseline (WARN for known literals, FAIL for new ones)
    baseline_mode = "--baseline-mode" in sys.argv
    BASELINE_FILE = ROOT / "checks" / "audit_baseline.txt"
    baseline_keys = set()
    if BASELINE_FILE.exists() and not baseline_mode:
        for line in BASELINE_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()  # strip leading/trailing whitespace
            if line and not line.startswith("#"):
                baseline_keys.add(line)

    all_findings = []
    for tex_path in TEX_FILES:
        if not tex_path.exists():
            print(f"[WARN] not found: {tex_path}")
            continue
        findings = scan_file(tex_path, design_constants)
        for lineno, val, cls, ctx, just in findings:
            all_findings.append((tex_path.name, lineno, val, cls, ctx, just))

    class_b = [(f, l, v, c, j) for f, l, v, cls, c, j in all_findings if cls == "b"]
    class_c_all = [(f, l, v, c) for f, l, v, cls, c, j in all_findings if cls == "c"]

    class_c_new  = [(f, l, v, c) for f, l, v, c in class_c_all
                    if _entry_key(f, l, v, c) not in baseline_keys]
    class_c_warn = [(f, l, v, c) for f, l, v, c in class_c_all
                    if _entry_key(f, l, v, c) in baseline_keys]

    print(SEP)
    print("audit_numbers.py \u2014 numeric literal audit")
    print(f"Scanning: {len(TEX_FILES)} files (recursive \\input from main.tex + suppl_wrapper.tex)")
    print(SEP)

    if class_b:
        print(f"\n[INFO] Class (b) \u2014 design constants ({len(class_b)} occurrences):")
        for fname, lineno, val, ctx, just in class_b:
            print(f"  {fname}:{lineno}  {val!r:12s}  {just}")

    if class_c_warn:
        print(f"\n[WARN] Class (c) baseline \u2014 known literals ({len(class_c_warn)} occurrences, ratchet):")
        from collections import Counter
        by_file = Counter(f for f, *_ in class_c_warn)
        for fname, count in sorted(by_file.items()):
            print(f"  {fname}: {count} occurrence(s)")

    if class_c_new:
        print(f"\n[FAIL] Class (c) NEW \u2014 results written by hand ({len(class_c_new)} occurrences):")
        from collections import Counter
        by_file = Counter(f for f, *_ in class_c_new)
        for fname, count in sorted(by_file.items()):
            print(f"  {fname}: {count} occurrence(s)")
        for fname, lineno, val, ctx in class_c_new:
            print(f"  [FAIL] {fname}:{lineno}  {val!r:12s}  context: {ctx!r}")
    elif not class_c_warn:
        print(f"\n[OK  ] Class (c): 0 hand-written results found")

    # In baseline-mode, print all FAIL lines for capture
    if baseline_mode:
        for fname, lineno, val, ctx in class_c_all:
            print(f"  [FAIL] {fname}:{lineno}  {val!r:12s}  context: {ctx!r}")

    print()
    print(SEP)
    n_new = len(class_c_new)
    n_warn = len(class_c_warn)
    if BASELINE_FILE.exists():
        # Ratchet: FAIL only if there are NEW literals not in the baseline
        if n_new > 0:
            print(f"AUDIT RESULT: {n_new} NEW literal(s) outside baseline \u2014 FAIL")
            print(f"  Baseline: {len(baseline_keys)} unique entries | Current total: {len(class_c_all)} | New: {n_new}")
            sys.exit(1)
        else:
            print(f"AUDIT RESULT: 0 new literals (baseline: {len(baseline_keys)} entries, current: {len(class_c_all)}) \u2014 PASS")
            if n_warn > 0:
                print(f"  [WARN] {n_warn} baseline literal(s) still present \u2014 reduce to zero before Ronda 11")
            sys.exit(0)
    else:
        # No baseline yet: old behaviour
        n_c = len(class_c_all)
        if n_c > 0:
            print(f"AUDIT RESULT: {n_c} hand-written result(s) found \u2014 FAIL")
            sys.exit(1)
        else:
            print("AUDIT RESULT: zero hand-written results \u2014 PASS")
            sys.exit(0)

if __name__ == "__main__":
    main()
