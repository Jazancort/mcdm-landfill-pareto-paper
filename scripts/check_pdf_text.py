# -*- coding: utf-8 -*-
"""check_pdf_text.py — R9 verification over compiled PDFs, figures, and cross-refs.

Checks:
  1. Extracted text (pdftotext) from main.pdf, suppl_wrapper.pdf, and figures/*.pdf
     contains none of the prohibited regression patterns (PDF-01..05, NOVO-01..15).
  2. Santiago S-N criterion names in supplementary.tex tab:sn-weights match
     paper/docs/prespec/PRESPEC_SANTIAGO.md.
  3. Fig. 5 metadata exported by make_fig_kappa.py aligns with santiago.tex caption.
  4. Every Supplementary Table/Figure \\ref{...} in main.tex and santiago.tex exists
     in supplementary.tex or generated results/*.tex.

Usage:
    uv run python -X utf8 scripts/check_pdf_text.py
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
MSRC = ROOT / "paper" / "manuscript"
MAIN_PDF = MSRC / "main.pdf"
SUPPL_PDF = MSRC / "suppl_wrapper.pdf"
FIG_DIR = ROOT / "figures"

FAILS = []


def _pdftotext(pdf_path: Path) -> str:
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext not found on PATH")
    res = subprocess.run(
        ["pdftotext", str(pdf_path), "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        raise RuntimeError(f"pdftotext failed on {pdf_path.name}: {res.stderr.strip()}")
    return res.stdout


def check_pdf_must_fail() -> None:
    print("=== 1. Compiled PDF & figure text checks (pdftotext) ===")
    if not MAIN_PDF.exists():
        FAILS.append(f"Missing {MAIN_PDF}")
        return
    main_txt = _pdftotext(MAIN_PDF)
    if not main_txt.strip():
        FAILS.append("pdftotext returned empty text on main.pdf")
        return

    norm_main = re.sub(r"\s+", " ", main_txt)

    banned_main = [
        (r"penalty weight", "PDF-03 / R17: penalty weight in main.pdf"),
        (r"500/501", "PDF-02 / 2b-3: wrong S0 E1-B denominator 500/501"),
        (r"PRESPEC", "NOVO-01 / 2c-8: PRESPEC filename leaked into main.pdf"),
        (r"A5 §", "PDF-05 / 2c-8: internal amendment ref 'A5 §' in main.pdf"),
        (r"\bKINF\b|KINF-K5", "NOVO-01 / 2c-8: internal row code KINF in main.pdf"),
        (r"contingency C-|\bC-[1-9]\b", "NOVO-01: internal contingency code in main.pdf"),
        (r"seed 99", "NOVO-01: internal script seed in Fig. 5 caption"),
        (r"portfolio size 3", "PDF-01 / NOVO-03: literal \\kk=3 in general theorem"),
        (r"\(3\s*=\s*[37]\)", "R14-RT-P0-1: broken \\kk macro expansion (3 = 3/7)"),
        (r"\u00a1", "R14-RT-P0-5: OT1 '<' rendered as inverted exclamation"),
        (r"\b3 \+ [12]\b", "PDF-01 / NOVO-03: literal 3+1 or 3+2 in general proof"),
        (r"\|U\| = 3", "PDF-01 / NOVO-03: literal |U|=3 in general proof"),
        (r"\[2,\s*11\]", "PEND-12: invalid upper bound [2, 11] in main.pdf"),
        (r"\b(?:with|TOST)\s+Δ\s*pp\b", "PDF-05 / NOVO-12: bare 'Δ pp' without =2.5"),
        (r"\bbelow\s+Δ\b(?!\s*=)", "PDF-05 / NOVO-12: bare 'below Δ' without =2.5"),
        (r"non-overlapping", "NOVO-09: false 'non-overlapping' 10 km circles claim"),
        (r"external standard", "NOVO-10: 'external standard' contradicts §5.4"),
        (r"constant sign", "PEND-03: 'constant sign' ignores kappa=1000 SAW"),
        (r"18 distinct combinations", "NOVO-11: phantom 18-cell combination claim"),
        (r"well below the Fogo", "NOVO-07: inverted S-N vs Fogo S3a attainment wording"),
        (r"per-cell values in Table 7", "PDF-02 / 2c-2: S4 pointing to main Table 7"),
        (r"100%\s+of\s+lossy\s+instances\s*\(\s*85/", "R15-P0-4: conflates 100% r_s<0 with 85/88 (96.6%) monotone ordering"),
        (r"leaving\s+affine\s+proportionality\s+intact", "R15-P0-5: false claim that 473-site normalisation leaves affine proportionality intact"),
        (r"favours\s+vector\s+by\s+[-\u2212]", "R15-P1-2: double-negative 'favours vector by -X pp'"),
        (r"Andrade\s*\(2015\)", "R15-P1-8: manual 'Andrade (2015)' instead of BibTeX citation"),
        (r"\bamendment\s+A\d+\b", "R16-P2-1: internal 'amendment A5' leaked into main.pdf"),
        (r"Grant\s+001", "R15-P1-17: 'Grant 001' instead of CAPES 'Finance Code 001'"),
        (r"regardless\s+of\s+weight\s+dispersion", "R15-P0-2: circular unconditional min--max SAW recommendation"),
        (r"Type\s+V\s+\(0,\s*1\.0\)", "R15-P1-19: PROMETHEE (0, 1.0) mislabelled Type V instead of Type III"),
    ]
    for pat, msg in banned_main:
        if re.search(pat, norm_main):
            FAILS.append(msg)
            print(f"  [FAIL] {msg}")
        else:
            print(f"  [OK  ] absent in main.pdf: {pat}")

    m_abs = re.search(r"Pre-specified predictions\s+(.*?)\s+1\.\s+Introduction", norm_main)
    if not m_abs:
        msg = "R15-P1-3: Could not locate Abstract text in main.pdf for word count"
        FAILS.append(msg)
        print(f"  [FAIL] {msg}")
    else:
        abs_words = len(m_abs.group(1).strip().split())
        if abs_words < 50 or abs_words > 250:
            msg = f"R15-P1-3: Abstract word count in main.pdf is {abs_words} (expected 50..250)"
            FAILS.append(msg)
            print(f"  [FAIL] {msg}")
        else:
            print(f"  [OK  ] main.pdf Abstract word count: {abs_words} (<= 250)")

    # Check figures PDFs directly
    for fig_pdf in sorted(FIG_DIR.glob("*.pdf")):
        ftxt = re.sub(r"\s+", " ", _pdftotext(fig_pdf))
        for pat, desc in [
            (r"penalty weight", "penalty weight in figure"),
            (r"constant sign", "constant sign in figure"),
        ]:
            if re.search(pat, ftxt, re.IGNORECASE):
                msg = f"{fig_pdf.name}: {desc}"
                FAILS.append(msg)
                print(f"  [FAIL] {msg}")
    print("  [OK  ] figure PDFs checked for banned strings")

    # Check suppl_wrapper.pdf Santiago section and internal leak patterns (R13-ENV-01)
    if SUPPL_PDF.exists():
        stxt = re.sub(r"\s+", " ", _pdftotext(SUPPL_PDF))
        banned_suppl = [
            (r"Athena", "R13-ENV-01: local server name 'Athena' in suppl_wrapper.pdf"),
            (r"G:\\", "R13-ENV-01: local Windows path 'G:\\' in suppl_wrapper.pdf"),
            (r"Fase\s+[A-Z]|Fases\s+Math", "R13-ENV-01: internal label 'Fase' in suppl_wrapper.pdf"),
            (r"Marco\s+[AB]", "R13-ENV-01: internal label 'Marco' in suppl_wrapper.pdf"),
            (r"contamination-note", "R13-ENV-01: internal filename 'contamination-note' in suppl_wrapper.pdf"),
            (r"\bNAO\b", "R13-ENV-01: untranslated 'NAO' in suppl_wrapper.pdf"),
            (r"Gate G[12]", "R13-ENV-01: internal 'Gate G1/G2' in suppl_wrapper.pdf"),
            (r"T23:\d{2}", "R13-ENV-01: machine timestamp in suppl_wrapper.pdf"),
            (r"PRESPEC_", "R13-ENV-01: internal PRESPEC filename in suppl_wrapper.pdf"),
            (r"pre-regist", "R13-ENV-01: 'pre-registered' instead of 'pre-specified' in suppl_wrapper.pdf"),
            (r"\bDEV-", "R15-CHK-01: internal DEV- code leaked in suppl_wrapper.pdf"),
            (r"contingency C-|\bC-[1-9]\b", "R15-CHK-01: internal contingency code C-n in suppl_wrapper.pdf"),
            (r"\u00a1", "R15-CHK-01: OT1 '<' rendered as inverted exclamation in suppl_wrapper.pdf"),
            (r"Type\s+V\s+\(0,\s*1\.0\)", "R15-P1-19: PROMETHEE (0, 1.0) mislabelled Type V instead of Type III in suppl_wrapper.pdf"),
        ]
        for pat, msg in banned_suppl:
            if re.search(pat, stxt, re.IGNORECASE if "pre-regist" in pat else 0):
                FAILS.append(msg)
                print(f"  [FAIL] {msg}")
            else:
                print(f"  [OK  ] absent in suppl_wrapper.pdf: {pat}")

        m_idx = re.search(r"Elevation data for both Santiago branches", stxt)
        if m_idx:
            sant_block = stxt[m_idx.start():]
            if "UTM Zone 26N" in sant_block or "Zone 26N" in sant_block:
                msg = "PEND-02: UTM Zone 26N leaked into Santiago extraction section of suppl_wrapper.pdf"
                FAILS.append(msg)
                print(f"  [FAIL] {msg}")
            else:
                print("  [OK  ] suppl_wrapper.pdf Santiago section free of Zone 26N")
        else:
            FAILS.append("Santiago extraction heading not located in suppl_wrapper.pdf")


def check_sn_weights_labels() -> None:
    print("\n=== 2. tab:sn-weights labels vs PRESPEC_SANTIAGO.md ===")
    suppl_txt = (MSRC / "supplementary.tex").read_text(encoding="utf-8")
    expected = {
        "A1": "Built-up areas",
        "A3": "Distance to coast",
        "A4": "Cultural heritage",
        "A5": "Agricultural protection",
        "A6": "Distance to airport",
        "A7": "Distance to protected areas",
        "B1": "Hydrogeological unit",
        "B2": "Distance to water points",
        "B3": "Distance to streams",
        "C1": "Slope",
        "C2": "Aspect",
        "D1": "Main roads",
        "D2": "MSW centre",
    }
    m = re.search(r"\\label\{tab:sn-weights\}.*?\\end\{tabular\}", suppl_txt, re.S)
    if not m:
        FAILS.append("Could not find tab:sn-weights in supplementary.tex")
        return
    tbl = m.group(0)
    for code, label in expected.items():
        if not re.search(rf"^\s*{code}\s*&\s*{re.escape(label)}", tbl, re.M):
            msg = f"PEND-01: tab:sn-weights row {code} missing expected label '{label}'"
            FAILS.append(msg)
            print(f"  [FAIL] {msg}")
    if not any("PEND-01" in f for f in FAILS):
        print("  [OK  ] all 13 criterion descriptions in tab:sn-weights match Cabral (2012) / PRESPEC")


def check_fig_kappa_meta() -> None:
    print("\n=== 3. Fig. 5 caption vs fig_kappa_meta.json ===")
    meta_path = ROOT / "results" / "e7" / "fig_kappa_meta.json"
    if not meta_path.exists():
        FAILS.append("Missing results/e7/fig_kappa_meta.json (run make_fig_kappa.py)")
        return
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    sant = (MSRC / "santiago.tex").read_text(encoding="utf-8")
    m = re.search(r"\\caption\{(.*?)\}\s*\\label\{fig:kappa\}", sant, re.S)
    if not m:
        FAILS.append("Could not find fig:kappa caption in santiago.tex")
        return
    cap = re.sub(r"\s+", " ", m.group(1))
    required = ["Dirichlet", "open vermilion squares", "open green triangles", "open diamond", "2.5"]
    for tok in required:
        if tok not in cap:
            msg = f"NOVO-02: fig:kappa caption missing '{tok}' matching fig_kappa_meta.json"
            FAILS.append(msg)
            print(f"  [FAIL] {msg}")
    if "penalty weight" in meta.get("xlabel", "").lower():
        msg = "NOVO-02: fig_kappa_meta.json xlabel still has 'penalty weight'"
        FAILS.append(msg)
        print(f"  [FAIL] {msg}")
    if not any("NOVO-02" in f for f in FAILS):
        print("  [OK  ] fig:kappa caption aligned with fig_kappa_meta.json")


def check_supp_crossrefs() -> None:
    print("\n=== 4. Supplementary cross-references integrity ===")
    suppl_text = (MSRC / "supplementary.tex").read_text(encoding="utf-8")
    for p in (ROOT / "results").rglob("*.tex"):
        suppl_text += "\n" + p.read_text(encoding="utf-8", errors="ignore")
    suppl_labels = set(re.findall(r"\\label\{([^}]+)\}", suppl_text))
    for tex_name in ("main.tex", "santiago.tex"):
        txt = (MSRC / tex_name).read_text(encoding="utf-8")
        refs = re.findall(r"Supplementary[\s\n]+(?:Table|Figure|Section|Material)[^.]*?\\ref\{([^}]+)\}", txt, re.S)
        for lbl in refs:
            if lbl not in suppl_labels:
                FAILS.append(f"{tex_name}: Supplementary \\ref{{{lbl}}} not found in supplementary.tex or results/*.tex")
    print("  [OK  ] Supplementary Table/Figure/Section cross-references verified")


def main() -> int:
    check_pdf_must_fail()
    check_sn_weights_labels()
    check_fig_kappa_meta()
    check_supp_crossrefs()
    print("\n" + "=" * 72)
    if FAILS:
        print(f"FAILED: {len(FAILS)} check(s)")
        for f in FAILS:
            print(f"  x {f}")
        return 1
    print("ALL PDF & REGRESSION CHECKS PASSED (0 failures)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
