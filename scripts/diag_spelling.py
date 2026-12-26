# -*- coding: utf-8 -*-
"""diag_spelling.py — Diagnóstico 8-6: variantes de termos, espaçamento de %, UK/US.

Lê main.tex, santiago.tex, supplementary.tex e reporta:
  1. Variantes de min-max (minmax, min-max, min--max vs min\u2013max)
  2. Espaçamento de % (deve ser sem espaço: 25%)
  3. Grafias US que devem ser UK

Não altera nenhum ficheiro.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).parent.parent
FILES = {
    'main.tex':          ROOT / 'paper/manuscript/main.tex',
    'santiago.tex':      ROOT / 'paper/manuscript/santiago.tex',
    'supplementary.tex': ROOT / 'paper/manuscript/supplementary.tex',
}

SEP  = '=' * 72
SEP2 = '-' * 72

def search(txt, pat, flags=0):
    """Return list of (lineno, line) for lines matching pat."""
    return [
        (i + 1, line)
        for i, line in enumerate(txt.splitlines())
        if re.search(pat, line, flags)
        and not line.lstrip().startswith('%')
    ]

def report(label, fname, hits, max_show=8):
    if hits:
        print(f'  [{label}] {fname}: {len(hits)} hit(s)')
        for ln, line in hits[:max_show]:
            print(f'    L{ln}: {line.strip()[:110]}')

# ─────────────────────────────────────────────────────────────────────────────
# §1  Variantes de min-max
# ─────────────────────────────────────────────────────────────────────────────
print(SEP)
print('§1  VARIANTES DE min-max')
print(SEP)

TERM_PATS = [
    ('minmax (bad)',       r'(?<![\\{])minmax(?![a-zA-Z])'),
    ('min-max (bad hyphen)', r'min-max'),
    ('min--max (bad)',     r'min--max'),
    ('min\u2013max (OK)',  r'min\u2013max'),
]

for fname, fpath in FILES.items():
    txt = fpath.read_text(encoding='utf-8')
    for label, pat in TERM_PATS:
        hits = search(txt, pat)
        report(label, fname, hits)

# ─────────────────────────────────────────────────────────────────────────────
# §2  Espaçamento de %
# ─────────────────────────────────────────────────────────────────────────────
print()
print(SEP)
print('§2  ESPAÇAMENTO DE %')
print(SEP)
print('  Regra: sem espaço entre número e \\% (ex: 25\\%, não 25 \\%)')

for fname, fpath in FILES.items():
    txt = fpath.read_text(encoding='utf-8')
    # digit(s) followed by one or more spaces then \% or bare %
    hits = search(txt, r'\d+\s+\\?%')
    report('digit SPACE %', fname, hits)

# ─────────────────────────────────────────────────────────────────────────────
# §3  Grafias US → UK
# ─────────────────────────────────────────────────────────────────────────────
print()
print(SEP)
print('§3  GRAFIAS US (devem ser UK)')
print(SEP)

US_UK = [
    ('analy[sz]e',      'analyse'),
    ('analy[sz]ing',    'analysing'),
    ('analy[sz]ed',     'analysed'),
    ('optimi[sz]ation', 'optimisation'),
    ('optimi[sz]ing',   'optimising'),
    ('normali[sz]e',    'normalise'),
    ('normali[sz]ing',  'normalising'),
    ('normali[sz]ed',   'normalised'),
    ('colou?r',         'colour'),   # catches 'color'
    ('behavio[u]?r',    'behaviour'),
    ('favou?r',         'favour'),
    ('cent[re|er]',     'centre'),
    ('modell?ing',      'modelling'),
    ('modell?ed',       'modelled'),
    ('labell?ing',      'labelling'),
    ('labell?ed',       'labelled'),
    ('minimi[sz]ation', 'minimisation'),
    ('maximi[sz]ation', 'maximisation'),
    ('characteri[sz]e', 'characterise'),
    ('recogni[sz]e',    'recognise'),
    ('emphasi[sz]e',    'emphasise'),
    ('prioriti[sz]e',   'prioritise'),
    ('summari[sz]e',    'summarise'),
    ('utili[sz]e',      'utilise'),
    ('utili[sz]ing',    'utilising'),
]

# Only flag the US variant (with 'z')
US_ONLY = [
    (r'\banalyze\b',        'analyse'),
    (r'\banalyzing\b',      'analysing'),
    (r'\banalyzed\b',       'analysed'),
    (r'\boptimization\b',   'optimisation'),
    (r'\boptimizing\b',     'optimising'),
    (r'\bnormalize\b',      'normalise'),
    (r'\bnormalizing\b',    'normalising'),
    (r'\bnormalized\b',     'normalised'),
    (r'\bcolor\b',          'colour'),
    (r'\bbehavior\b',       'behaviour'),
    (r'\bfavor\b',          'favour'),
    (r'\bcenter\b',         'centre'),
    (r'\bmodeling\b',       'modelling'),
    (r'\bmodeled\b',        'modelled'),
    (r'\blabeling\b',       'labelling'),
    (r'\blabeled\b',        'labelled'),
    (r'\bminimization\b',   'minimisation'),
    (r'\bmaximization\b',   'maximisation'),
    (r'\bcharacterize\b',   'characterise'),
    (r'\brecognize\b',      'recognise'),
    (r'\bemphasize\b',      'emphasise'),
    (r'\bprioritize\b',     'prioritise'),
    (r'\bsummarize\b',      'summarise'),
    (r'\butilize\b',        'utilise'),
    (r'\butilizing\b',      'utilising'),
]

found_us = False
for us_pat, uk in US_ONLY:
    for fname, fpath in FILES.items():
        txt = fpath.read_text(encoding='utf-8')
        hits = search(txt, us_pat, re.IGNORECASE)
        if hits:
            found_us = True
            report(f'{us_pat} -> {uk}', fname, hits)

if not found_us:
    print('  OK — nenhuma grafia US encontrada')

# ─────────────────────────────────────────────────────────────────────────────
# §4  Outros termos a verificar
# ─────────────────────────────────────────────────────────────────────────────
print()
print(SEP)
print('§4  OUTROS TERMOS')
print(SEP)

OTHER = [
    (r'\bvector normaliz',  'vector normalisation (check)'),
    (r'\bmin-max normaliz', 'min-max normalisation (check)'),
    (r'\bgreedy\b',         'greedy (OK — check capitalisation)'),
    (r'\boptimal\b',        'optimal (OK — check capitalisation)'),
    (r'e\.g\.,',            'e.g., (OK)'),
    (r'i\.e\.,',            'i.e., (OK)'),
    (r'\bviz\.',            'viz. (check)'),
]

for pat, label in OTHER:
    for fname, fpath in FILES.items():
        txt = fpath.read_text(encoding='utf-8')
        hits = search(txt, pat, re.IGNORECASE)
        if hits:
            report(label, fname, hits)

print()
print(SEP)
print('DIAGNÓSTICO COMPLETO')
print(SEP)
