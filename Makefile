# Reproducible pipeline for the Online Retail market-basket study.
# `make all` = download -> clean -> EDA -> mining -> rules -> segments -> benchmark -> report assets -> tests
PY      ?= .venv/bin/python
export PYTHONPATH := src
export PYTHONHASHSEED := 42
export MPLBACKEND := Agg

.PHONY: all venv data eda quality mining rules segments benchmark benchmark-quick slides test typecheck demo demo-zh clean distclean

BENCH ?= full
BENCH_TARGET := $(if $(filter quick,$(BENCH)),benchmark-quick,benchmark)

all: data eda quality mining rules segments $(BENCH_TARGET) slides test

# Python >= 3.12 is required (pinned versions in requirements.txt). Picks the first
# python3.13 / python3.12 / python3 on PATH that is >= 3.12;
# override with `make data PYTHON=/path/to/python3.12`.
PYTHON ?= $(shell for p in python3.13 python3.12 python3; do command -v $$p >/dev/null 2>&1 && $$p -c 'import sys; sys.exit(sys.version_info < (3, 12))' && echo $$p && break; done)

venv: .venv/.installed
.venv/.installed: requirements.txt
	@if [ -z "$(PYTHON)" ]; then \
	  echo "ERROR: Python 3.12+ not found (python3 is $$(python3 --version 2>&1))."; \
	  echo "  macOS:  brew install python@3.12"; \
	  echo "  Ubuntu: sudo apt install python3.12 python3.12-venv"; \
	  echo "  or:     make data PYTHON=/path/to/python3.12"; \
	  exit 1; fi
	@echo "using $(PYTHON): $$($(PYTHON) --version)"
	$(PYTHON) -m venv --clear .venv
	.venv/bin/pip install -q --upgrade pip
	.venv/bin/pip install -q -r requirements.txt
	touch .venv/.installed

data: venv
	$(PY) -m bda.data
	$(PY) -m bda.cleaning

eda: data
	$(PY) -m bda.eda

quality: data
	$(PY) -m bda.quality

mining: data
	$(PY) -m bda.mining

rules: mining
	$(PY) -m bda.rules_pipeline

segments: data
	$(PY) -m bda.segments_pipeline

benchmark: data
	$(PY) -m bda.benchmark
	$(PY) -m bda.perf_analysis

benchmark-quick: data
	$(PY) -m bda.benchmark --quick

slides:
	-npx --yes @marp-team/marp-cli@4 slides.md --pdf --allow-local-files -o slides.pdf

test: venv
	$(PY) -m pytest -q

typecheck: venv
	$(PY) -m mypy src/bda

demo:
	BDA_LANG=en $(PY) -m streamlit run app/streamlit_app.py

demo-zh:
	BDA_LANG=zh $(PY) -m streamlit run app/streamlit_app.py

clean:
	rm -rf results/* figures/* data/processed/*

distclean: clean
	rm -rf data/raw/* .venv
