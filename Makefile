# Makefile for normalisation paper
# Cross-platform: Linux / macOS / Windows (tested with mingw32-make on Windows)
#
# Usage:
#   make macros             : regenerate macros from data sources (SHA-verified)
#   make check              : run 17 consistency, provenance, and audit checks (exit 0 = all pass)
#   make paper              : compile main.pdf and suppl_wrapper.pdf via scripts/build_paper.py
#   make figures            : regenerate all 6 main/supplementary figures and graphical abstract
#   make graphical_abstract : regenerate Elsevier graphical abstract
#   make all                : macros + paper + check
#   make reproduce          : verify inputs + macros + paper + check (full pipeline)
#   make clean              : remove build/ directory
#
# Requirements: uv, pdflatex + bibtex (TeX Live / MiKTeX), Python >= 3.12
# Set MCDM_DATA_DIR to the path of the non-versioned GIS data directory.

PYTHON   = uv run python
BUILD    = build/paper
MSRC     = paper/manuscript

.PHONY: all macros check paper figures graphical_abstract markers reproduce clean

all: macros paper check

figures:
	$(PYTHON) scripts/fig_F1_slope_weights.py
	$(PYTHON) scripts/fig_F3_pareto.py
	$(PYTHON) scripts/fig_F4_map.py
	$(PYTHON) scripts/fig_F5_binary_amplitude.py
	$(PYTHON) scripts/make_fig_kappa.py
	$(PYTHON) scripts/capture_workflow.py
	$(PYTHON) paper/figs/src/fig_graphical_abstract.py

graphical_abstract:
	$(PYTHON) paper/figs/src/fig_graphical_abstract.py

macros:
	$(PYTHON) scripts/make_santiago_macros.py

check: macros
	$(PYTHON) -X utf8 scripts/run_checks.py

markers:
	$(PYTHON) -c "import subprocess,sys; r=subprocess.run(['python','-c',\"import re,pathlib; files=list(pathlib.Path('paper/manuscript').glob('*.tex')); matches=[f'{f.name}:{i+1}: {l.rstrip()}' for f in files for i,l in enumerate(f.read_text('utf-8',errors='replace').splitlines()) if re.search(r'\\\\[[A-Z-]+\\\\]|TODO|XXX',l) and not l.lstrip().startswith('%')]; [print(m) for m in matches]; sys.exit(1 if matches else 0)\"],capture_output=False); sys.exit(r.returncode)"

paper:
	$(PYTHON) scripts/build_paper.py --build-dir $(BUILD) --src-dir $(MSRC)

reproduce:
	$(PYTHON) -X utf8 scripts/check_inputs.py
	$(PYTHON) scripts/make_santiago_macros.py
	$(PYTHON) scripts/build_paper.py --build-dir $(BUILD) --src-dir $(MSRC)
	$(PYTHON) -X utf8 scripts/run_checks.py

clean:
	$(PYTHON) -c "import shutil; shutil.rmtree('$(BUILD)', ignore_errors=True)"
