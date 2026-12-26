<p align="center">
  <h1 align="center">MCDM Landfill Pareto</h1>
  <p align="center">
    Source code, data, and manuscript for<br>
    <strong>Normalisation as implicit re-weighting in multi-criteria portfolio selection:<br>
    closed form and frontier loss under the elicited value model</strong><br>
    <em>Omega: The International Journal of Management Science</em><br>
    <em>(submitted)</em>
  </p>
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12+-blue?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://numpy.org/"><img src="https://img.shields.io/badge/numpy-1.24+-013243?logo=numpy&logoColor=white" alt="numpy"></a>
  <a href="https://pandas.pydata.org/"><img src="https://img.shields.io/badge/pandas-2.0+-150458?logo=pandas&logoColor=white" alt="pandas"></a>
  <a href="https://scipy.org/"><img src="https://img.shields.io/badge/scipy-1.10+-8CAAE6?logo=scipy&logoColor=white" alt="scipy"></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-lightgrey" alt="License"></a>
  <a href="https://doi.org/10.5281/zenodo.23676428"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.23676428.svg" alt="DOI"></a>
</p>

---

## Overview

This repository contains the manuscript source, supplementary material, pre-specification documents, and replication pipeline for a study examining how score normalisation implicitly re-weights criteria in multi-criteria portfolio selection.

**Central question:** How much Pareto efficiency does normalisation choice cost in multi-criteria portfolio siting, and why?

The study enumerates all **1,944,653 feasible three-site portfolios** ($d_{\min} = 10\,\mathrm{km}$) from **389 admissible candidate sites** on Fogo Island, Cabo Verde, computes the exact three-objective Pareto frontier, and evaluates a balanced $2^3$ factorial design (SAW vs. TOPSIS; min-max vs. vector normalisation; greedy top-down assembly vs. exact 0-1 integer linear programming over maximal cliques) across Dirichlet concentration $\kappa \in \{25, 50, 100, 200, 400, 1000\}$. The evaluation is extended with VIKOR and PROMETHEE II stochastic runs, high-cardinality MILP benchmarks ($k \in \{5, 10\}$, Experiment E8), post hoc diagnostics of the Fogo contrasts (Experiment E9), symmetric Convention B orientation diagnostics, and two internal replication branches on Santiago Island (S-T, $N = 601$; S-N, $N = 178$).

**Main finding:** Under Convention A against $\mathcal{F}_{\mathrm{mm}}$ on Fogo, pooled greedy min-max normalisation outperforms vector normalisation by **+25.4 pp** at $\kappa = 200$ (95% CI `[+21.2, +29.7]`) and across all detectable regimes ($\kappa \le 400$ and S-T). Analytically, under additive aggregation and fixed affine normalisation maps, effective weights satisfy $w_j^{\mathrm{eff}} \propto w_j A_j$, and exact portfolio assembly is Pareto-efficient on every $r$-separated instance if and only if column amplitudes are constant within each objective group (Theorem 1).

---

## Key Results ($\kappa = 200$, 500 draws, Fogo Island)

### Frontier Attainment $Q_2$ (%) and Expected Shortfall $Q_3$ (%)

| Aggregation | Normalisation | Assembly | $Q_2$ (%) | $Q_3$ (%) | Cond. gap (%) |
|:-----------:|:-------------:|:--------:|----------:|----------:|--------------:|
| SAW | min-max | greedy | 86.0 | 0.18 | 1.3 |
| SAW | min-max | **optimal** | **100.0** | 0.00 | ... |
| SAW | vector | greedy | 66.2 | 0.86 | 2.5 |
| SAW | vector | optimal | 56.8 | 0.87 | 2.0 |
| TOPSIS | min-max | greedy | 94.4 | 0.09 | 1.6 |
| TOPSIS | min-max | optimal | 96.6 | 0.05 | 1.4 |
| TOPSIS | vector | greedy | 63.4 | 1.14 | 3.1 |
| TOPSIS | vector | optimal | 52.4 | 1.11 | 2.3 |

SAW/min-max/optimal = 100.0% holds by Theorem 1 for any instance with group-constant amplitudes. $Q_3$ measures expected gap as a percentage of attainable range; conditional gap is $Q_3 / (1 - Q_2)$.

### Main Paired Bootstrap Contrasts (`seed=42`, $B = 10{,}000$)

| Contrast | Effect (pp) | 95% CI |
|:---------|------------:|:------:|
| Normalisation, greedy | +25.4 | [+21.2, +29.7] |
| Normalisation, informative cells | +31.7 | [+27.7, +35.7] |
| Aggregation SAW minus TOPSIS | -0.4 | [-2.1, +1.3] |
| Assembly x normalisation (TOPSIS) | +13.2 | [+9.6, +17.0] |
| Assembly, SAW/vector | -9.4 | [-12.4, -6.4] |
| Assembly, TOPSIS/vector | -11.0 | [-14.2, -7.8] |

TOST aggregation equivalence at $\kappa = 200$ ($\Delta = 2.5\,\mathrm{pp}$): $p = 0.010$ (raw exact value reported in `main.tex`).

---

## Reproduction Pipeline

### Full Replication

Execute the end-to-end build and verification pipeline (inputs, macros, PDF compilation, and 17 audit checks):

```bash
export MCDM_DATA_DIR=/path/to/mcdm_data   # Linux/macOS
# $env:MCDM_DATA_DIR = "C:\path\to\mcdm_data"  # Windows
make reproduce
```

`make reproduce` executes four stages in order matching `Makefile`:
1. `scripts/check_inputs.py`: verifies SHA-256 checksums of non-versioned Fogo GIS inputs.
2. `scripts/make_santiago_macros.py`: regenerates Santiago LaTeX macro definitions from pre-computed results.
3. `scripts/build_paper.py`: compiles `paper/manuscript/main.pdf` and `paper/manuscript/suppl_wrapper.pdf` with `pdflatex` and `bibtex`.
4. `scripts/run_checks.py`: executes all 17 verification scripts, including `check_pdf_text.py` over the newly built PDFs.

Useful targets:
- `make figures`: regenerates all 6 publication figures and `fig_graphical_abstract.png`.
- `make paper`: compiles both PDFs into `paper/manuscript/`.
- `make check`: updates Santiago macros and runs `scripts/run_checks.py`.
- `make clean`: removes `build/paper/`.

#### Non-versioned Fogo GIS inputs (SHA-256)

Three external spatial CSV files live outside the repository under `MCDM_DATA_DIR` (derived from [Azancort Neto 2026](https://zenodo.org/records/17704387)):

| File | SHA-256 (first 16 hex) |
|:-----|:-----------------------|
| `results_cache/df_real_data_cached.csv` | `234f6e1c2697ea54` |
| `.../exhaustive_search_pareto.csv` | `ae4efe96d02ee50c` |
| `.../best_compromise_sites.csv` | `b736c0e46486abae` |

Full paths and hashes are checked by `scripts/check_inputs.py`.

#### Seeds and Replicates

| Experiment | Script | `SEED` | Draws | Bootstrap `B` |
|:-----------|:-------|-------:|------:|--------------:|
| Fogo factorial (canonical) | `scripts/mc_unified.py` | 42 | 500 | 10,000 |
| E7 kappa sweep ($\kappa \in [25, 1000]$) | `scripts/run_e7_kappa_sweep.py` | 100 | 500 | 2,000 |
| E8 high-cardinality MILP ($k \in \{5, 10\}$) | `scripts/run_milp_benchmark.py` | 2026 | 50 | ... |
| Santiago MC | `scripts/run_santiago_mc.py` | per spec | 500 | 2,000 |
| Santiago prediction evaluation | `scripts/evaluate_santiago_predictions.py` | 20261104 | ... | 2,000 |
| E9 precision and kappa sweep ($\kappa \in \{50, 100, 200, 500, 1000\}$) | `scripts/r3_run.py x1` | 42 to 45 (per-block `SeedSequence`) | 20,000 to 40,000 | ... |
| E9 nominal weight vectors (100) | `scripts/r3_run.py x2` | 42 + vector index | 500 each | ... |
| E9 site subsamples (200 x 250 sites) | `scripts/r3_run.py x4` | 42 + replicate | 500 each | ... |
| E9 referee frontiers | `scripts/r3_run.py x5` | 42 | 2,000 per kappa | ... |
| E9 permeability removed / shuffled | `scripts/r3_run.py x6 --variant noperm\|permrand` | 1 to 3 | 6,000 per variant | ... |
| E9 objective grouping (P2, P3, P4) | `scripts/r3_partition.py P2\|P3\|P4` | 1 to 2 | 4,000 per grouping | ... |
| E9 physical description | `scripts/r3_physical.py` | 2027 | 500 | ... |
| E9 random-portfolio baseline | `scripts/r3_rand_base.py 7 100` | 7 | 100 x 100 portfolios | ... |

E9 runs are CPU-only (NumPy/SciPy; about 0.5 s per draw) and resumable: each block is written to `outputs/r3/<exp>/` and skipped if present. Consolidated results are in `outputs/r3/consolidated/`; `scripts/r3_analyze.py` writes `outputs/r3/analysis/`, and `scripts/make_r3_macros.py` and `scripts/make_r3_tables.py` regenerate `macros/macros_r3*.tex` and `results/r3/*.tex`, the only source of E9 numbers in the manuscript.
All configured seeds are checked automatically by `scripts/check_seeds.py`.

---

## Quick Start

### Requirements

- Python 3.12+ managed with [uv](https://docs.astral.sh/uv/)
- `pdflatex` and `bibtex` (TeX Live 2023+ or MiKTeX)
- Playwright + Chromium (optional, only for regenerating `figures/fig_workflow.pdf/.png` via `scripts/capture_workflow.py`)

### Clone and verify

```bash
git clone https://github.com/Jazancort/mcdm-landfill-pareto-paper.git
cd mcdm-landfill-pareto-paper
uv sync
uv run python -X utf8 scripts/run_checks.py
```

### Build manuscript locally or in Overleaf

- **Local:** run `uv run python -X utf8 scripts/build_paper.py`. Outputs are written to `paper/manuscript/main.pdf` and `paper/manuscript/suppl_wrapper.pdf`.
- **Overleaf:** upload the repository archive, set compiler to **pdfLaTeX**, and set main document to `paper/manuscript/main.tex`.

---

## Repository Structure

```text
mcdm-landfill-pareto-paper/
├── .zenodo.json                      Zenodo release metadata (v2.0)
├── CITATION.cff                      Citation file format metadata
├── CHANGELOG.md                      Version history
├── LICENSE                           MIT licence
├── Makefile                          Reproducible build and check targets
├── README.md                         Package documentation
│
├── paper/
│   ├── manuscript/
│   │   ├── main.tex                  Main Omega manuscript (pdfLaTeX, cas-dc)
│   │   ├── santiago.tex              Section 8 (Santiago Island replication)
│   │   ├── suppl_wrapper.tex         Standalone Supplementary wrapper
│   │   ├── supplementary.tex         Supplementary appendices S1-S18
│   │   ├── refs.bib                  BibTeX database (93 entries)
│   │   ├── cas-dc.cls, cas-common.sty Elsevier class files
│   │   ├── main.pdf                  Compiled main manuscript
│   │   └── suppl_wrapper.pdf         Compiled supplementary PDF (built locally, not tracked)
│   ├── figs/src/                     Workflow HTML & graphical abstract source
│   └── submission/                   Omega cover letter and submission checklist
│
├── macros/                           Auto-generated and canonical LaTeX macros
├── figures/                          Active PDF + 300 dpi PNG figures
│   ├── fig_workflow.{pdf,png}
│   ├── fig_F1_slope_weights.{pdf,png}
│   ├── fig_F3_pareto.{pdf,png}
│   ├── fig_F4_map.{pdf,png}
│   ├── fig_F5_binary_amplitude.{pdf,png}
│   ├── fig_kappa_santiago.{pdf,png}
│   └── fig_graphical_abstract.png
│
├── scripts/                          Simulation, figure, PDF build, and 17 checks
├── results/                          Pre-computed CSV/JSON outputs and provenance
├── data/                             Spatial grids, feasibility masks, DEM crop
├── corpus/                           Pre-specified analysis plans (PRESPEC*.md)
├── checks/                           Number audit baseline and regression suite
└── src/                              Shared core modules
```

---

## Pre-Specification Note

Documents in `corpus/PRESPEC*.md` were committed with local Git timestamps prior to Stage 4 execution runs. As documented in manuscript Section 8.1, these serve as locally timestamped pre-specified analysis protocols rather than an independent third-party registry deposit.

---

## Citation

```bibtex
@article{AzancortNeto2026omega,
  author  = {Azancort Neto, Julio L.},
  title   = {Normalisation as implicit re-weighting in multi-criteria portfolio
             selection: closed form and frontier loss under the elicited value model},
  journal = {Omega},
  year    = {2026},
  doi     = {10.5281/zenodo.23676428},
  note    = {Submitted}
}
```

---

## License

Source code, pre-specification plans, and author-computed derivative tables are released under the [MIT License](LICENSE). OpenStreetMap vector derivatives included in the Santiago replication layers remain subject to ODbL v1.0.
