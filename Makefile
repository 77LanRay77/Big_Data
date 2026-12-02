# Reproducible pipeline for the Online Retail market-basket study.
# `make all` = download -> clean -> EDA -> mining -> rules -> segments -> benchmark -> report assets -> tests
PY      ?= .venv/bin/python
export PYTHONPATH := src
export PYTHONHASHSEED := 42
export MPLBACKEND := Agg

.PHONY: all venv data eda quality mining rules segments benchmark benchmark-quick slides test typecheck demo clean distclean

BENCH ?= full
BENCH_TARGET := $(if $(filter quick,$(BENCH)),benchmark-quick,benchmark)

all: data eda quality mining rules segments $(BENCH_TARGET) slides test

venv: .venv/.installed
.venv/.installed: requirements.txt
	python3 -m venv .venv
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
	$(PY) -m streamlit run app/streamlit_app.py

clean:
	rm -rf results/* figures/* data/processed/*

distclean: clean
	rm -rf data/raw/* .venv
