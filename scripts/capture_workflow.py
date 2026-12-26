# -*- coding: utf-8 -*-
"""capture_workflow.py -- Render paper/figs/src/fig_workflow.html to vector PDF and 300-DPI PNG.

Uses headless Google Chrome / Edge --print-to-pdf (matching @page CSS size)
and --screenshot (2x device scale) so the workflow diagram is reproducible
directly from `make figures`.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "paper" / "figs" / "src" / "fig_workflow.html"
OUT_PDF = ROOT / "figures" / "fig_workflow.pdf"
OUT_PNG = ROOT / "figures" / "fig_workflow.png"


def _find_browser() -> str:
    candidates = [
        shutil.which("chrome"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if c and Path(c).exists():
            return str(c)
    raise FileNotFoundError("Chrome or Edge executable not found for headless workflow capture.")


def main() -> None:
    if not HTML_PATH.exists():
        raise FileNotFoundError(HTML_PATH)
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    browser = _find_browser()
    uri = HTML_PATH.resolve().as_uri()

    # Capture vector PDF matching CSS @page size (no header/footer)
    subprocess.run(
        [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=3000",
            "--no-pdf-header-footer",
            f"--print-to-pdf={OUT_PDF}",
            uri,
        ],
        check=True,
    )
    # Capture crisp high-DPI PNG preview (exact container width 1650px x 2x DPR)
    subprocess.run(
        [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=3000",
            "--force-device-scale-factor=2",
            "--window-size=1650,552",
            "--hide-scrollbars",
            f"--screenshot={OUT_PNG}",
            uri,
        ],
        check=True,
    )
    print(f"  saved {OUT_PDF} ({OUT_PDF.stat().st_size} bytes)")
    print(f"  saved {OUT_PNG} ({OUT_PNG.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
