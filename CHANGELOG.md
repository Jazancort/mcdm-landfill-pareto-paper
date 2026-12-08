# Changelog

All notable changes to the replication package are documented here.

## [v2.0] - 2026-12-08

### Added
- Full *Omega* (Elsevier) manuscript (`main.tex` + `santiago.tex`) and companion Supplementary Material (`suppl_wrapper.tex` + `supplementary.tex`) compiled cleanly with `pdflatex` + `bibtex`.
- High-cardinality MILP extensions ($k \in \{5, 10\}$, Experiment E8: `run_milp_benchmark.py`) validating Benson efficiency and minimax-gap bounds.
- Stochastic extensions for VIKOR ($v \in \{0.25, 0.50, 0.75\}$) and continuous linear PROMETHEE II (Types III and V indifference/preference thresholds).
- Symmetric Convention B sensitivity diagnostics across Fogo and Santiago (`G_1 \cup G_2` complementation vs. uniform pre-norm benefit orientation; `scripts/run_santiago_convb_diag.py`).
- Santiago Island replication across S-T ($N = 601$, Fogo transfer) and S-N ($N = 178$, 12 active criteria, Cabral 2012 model), exploratory S-T exclusion sensitivity (`N = 362`), UTM aspect projection check, continuous additive $\varepsilon$-dominance shortfall, and ideal/nadir Pareto range sensitivity.
- Complete verification harness (`scripts/run_checks.py`, 17 automated audit scripts) covering data SHA-256 integrity, macro provenance (`results/macros_provenance.csv`), British terminology, numeric literal auditing, Crossref reference validation, and PDF text/float checks.
- Publication-grade figures: minimal vector workflow diagram (`fig_workflow`), slope-weights chart (`fig_F1_slope_weights`), Pareto frontier projection (`fig_F3_pareto`), topographic Fogo DEM relief map with Cabo Verde inset (`fig_F4_map`), binary amplitude analysis (`fig_F5_binary_amplitude`), $\kappa$-sensitivity plot (`fig_kappa_santiago`), and graphical abstract (`fig_graphical_abstract`), with overlap-free label placement and negative y-ticks on the $\kappa$ sweep.
- Expanded `scripts/check_pdf_text.py` regression guards and added `PRESPEC_SANTIAGO.md` §6 testability-gate verification and `K1`--`K4` verdict checks in `scripts/check_santiago_verdicts.py`.
- Resolved all round-16 audit items: exact zero-difference tie guard in `scripts/evaluate_santiago_predictions.py` (`S-T S6` $p = 1.0$), separated `{0, L, F, H}` ($100\%$) from `{L, F, H}` ($85/88$, $96.6\%$) in `Remark 10` and disclosed all five post hoc E6 specification amendments, aligned Supplementary Note 9 DiD values and Table 12 `(C2)`, added `S-T` `TV_B`/`TV_W` Convention B diagnostics (`macros_sant_convb.tex`), refined Table 1 column widths, and removed minor x-ticks on `fig_kappa_santiago`.

### Changed
- Aligned Zenodo, CITATION, README, Makefile, Cover Letter, Declaration of generative AI, CAPES Finance Code 001 Funding, and Acknowledgements metadata to release `v2.0` (`2026-12-08`).
- Configured `.gitattributes` `export-ignore` patterns so release archives exclude internal planning, draft, and diagnostic directories.
- Removed duplicate legacy `paper/manuscript/Makefile` and `paper/figs/final/` artifacts, leaving `figures/` as the single canonical output directory.

---

## [v1.1] - 2026-10-28

### Added
- Full reorganization into a clean, Zenodo-ready structure mirroring the
  `llm-knowledge-collapse-replication` package layout.
- `paper/scripts/analysis/bootstrap_contrasts.py`: bootstrap contrasts for
  both κ=200 (primary) and κ=50 (robustness check), saved to
  `paper/results/bootstrap_k50_k200.csv`.
- `paper/results/bootstrap_k50_k200.csv`: 5 bootstrap contrasts at κ=200 and
  κ=50 for the four main factorial cells.
- `paper/docs/prespec/` directory consolidating all ten pre-registration documents.
- `paper/docs/contamination-note.md`: full history of the aspect convention correction.
- `paper/figs/src/` directory with all figure generation scripts.
- `archive/` directory for development scripts and internal planning documents.

### Changed
- κ-sensitivity qualified in abstract, highlights, introduction, §8.5, and §9:
  normalization contrasts are robust across both κ values; aggregation and assembly
  contrasts are reported conditionally on κ.
- Table 6 now shows two columns (κ=200 and κ=50) for the main bootstrap contrasts.
- `paper/scripts/utils/aspect_utils.py`: geographic azimuth convention enforced
  consistently across all scripts (`theta_geo = (270 - theta_nb) % 360`).

### Fixed
- R-V (vector regret): corrected from 19.6–20.0% (mixed convention) to 6.2–6.4%
  (geographic azimuth). R-asp − R-V contrast corrected from −4.4 pp (artefact) to
  +9.4 pp [+6.6, +12.4] (true value). Commits `61d4686` and `c3db083`.
- Cross-references to `sec:refset` corrected to `rem:nonmonotone` / `sec:alignment`.
- Remark 6 geometric explanation rewritten; p-value removed (it was a tautology
  given linear normalization applied to WNW aspect values).
- §6.7 derivation uses consistent notation (x̃ throughout).

---

## [v1.0] - 2026-10-26

Initial public release. Contains:
- LaTeX manuscript source (`paper/manuscript/`).
- All six pre-registered experiments (E1–E6) and the main 2-cube Monte Carlo.
- Pre-computed result files (`paper/results/`).
- Input data for Fogo Island (473 candidate sites).
- Ten pre-registration documents.

## Milestone: Santiago Phase 1 verification

Pre-specification documents (`corpus/PRESPEC*.md`) are included with local git commit timestamps predating execution runs (described in the manuscript Section 8.1 as pre-specified rather than externally pre-registered).

## AHP eigendecomposition audit (point 1.2, 2026-10-29)

Andrade (2015) pairwise comparison matrix reconstructed from Table 3; eigendecomposition:

- lambda_max = 11.853
- CI = 0.085
- RI = 1.51
- CR = 0.056 < 0.10

The hardcoded weights in AzancortNeto2026 match Andrade's column-normalisation
priority vector (Table 5) to three decimal places (max |diff| = 0.001).
The principal eigenvector from the same matrix differs by up to 0.004.
Therefore sec 4.2 uses "column-normalised priority vector of Andrade (2015)"
as the stated method, which matches the actual values.

## Errata (2026-11-10)

**E1-B zero-regret draw fraction**: `RegretEoneBfracZero` corrected from 28% to 35.4%.
The fraction of draws in which the E1-B/optimal portfolio equals the
value-optimal portfolio t* was recomputed from the oracle CSV
(`e1_oracle_per_draw.csv`, SHA=913396ce): 177/500 draws have trio==t*,
giving 35.4% (not 28% as reported in v1.0–v1.1).
The correction was applied in commit `96ff26a` (2026-11-10).
All other E1 values (RegretEoneB, RegretEoneBMed, RegretEoneBSE,
RegretEoneBGrd, EoneVloss, EoneWloss) are unaffected.
