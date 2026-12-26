# -*- coding: utf-8 -*-
"""section_pages.py — Páginas por secção a partir de build/paper/main.aux.

Lê as entradas \@writefile{toc}{\contentsline {section/subsection}...}{PÁGINA}
do ficheiro .aux compilado e imprime uma tabela com página de início de cada
secção e número de páginas até à secção seguinte.

Usage:
    uv run python scripts/section_pages.py

Output: imprime tabela; não escreve ficheiros.
"""
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
AUX  = ROOT / "build" / "paper" / "main.aux"

# Regex para entradas TOC do pdflatex/latexmk
# \@writefile{toc}{\contentsline {LEVEL}{TITLE}{PAGE}{LABEL}}
TOC_RE = re.compile(
    r'\\@writefile\{toc\}\{\\contentsline \{(section|subsection|subsubsection)\}'
    r'\{(.+?)\}\{(\d+)\}'
)

def _strip_tex(s: str) -> str:
    """Remove comandos LaTeX simples para leitura humana."""
    s = re.sub(r'\\numberline \{[^}]*\}', '', s)
    s = re.sub(r'\\[a-zA-Z]+\{([^}]*)\}', r'\1', s)
    s = re.sub(r'\\[a-zA-Z]+', '', s)
    return s.strip()

def main() -> None:
    if not AUX.exists():
        print(f"AUX não encontrado: {AUX}")
        print("Corre 'make paper' primeiro.")
        return

    entries = []
    for line in AUX.read_text(encoding="utf-8", errors="replace").splitlines():
        m = TOC_RE.search(line)
        if m:
            level, title, page = m.group(1), m.group(2), int(m.group(3))
            entries.append((level, _strip_tex(title), page))

    if not entries:
        print("Nenhuma entrada TOC encontrada. Verifica se o .aux está actualizado.")
        return

    print(f"{'Pág':>4}  {'Dur':>4}  {'Nível':<14}  Título")
    print("-" * 72)
    for idx, (level, title, page) in enumerate(entries):
        next_page = entries[idx + 1][2] if idx + 1 < len(entries) else page
        dur = next_page - page
        indent = {"section": "", "subsection": "  ", "subsubsection": "    "}[level]
        title_short = (indent + title)[:60]
        print(f"  {page:>3}  {dur:>4}  {level:<14}  {title_short}", flush=True)

if __name__ == "__main__":
    main()
