# Simple commands for the whole project.
# Run "make all" to go from nothing to the built checks, detection test,
# scorecard and dashboard.

PY = .venv/bin/python
DBT = ../.venv/bin/dbt

.PHONY: all download load dbt checks detection fixtures record-run scorecard dashboard screenshots ci-gate lint test clean

# one command, end to end: download -> load -> dbt -> checks -> detection ->
# scorecard -> dashboard. If data/raw is empty, "make download" prints the exact
# CMS pages to open and the folder to drop the files in, then exits cleanly.
all: download load dbt checks detection scorecard dashboard

# 1. download and unzip the CMS DE-SynPUF CSVs into data/raw
download:
	$(PY) scripts/download_data.py

# 2. load the raw CSVs into the DuckDB database
load:
	$(PY) scripts/load_duckdb.py

# 3. build the dbt staging and mart models
dbt:
	cd medicare_dq && $(DBT) build --profiles-dir .

# build the check models and print the quality summary
checks:
	cd medicare_dq && $(DBT) build --profiles-dir .
	$(PY) scripts/run_checks.py

# Stage C: build the clean-base and planted databases, run the SAME check models
# against both targets, then write the precision/recall metrics. Idempotent: the
# build step drops and recreates the two databases each run. We use dbt run (not
# build) because the Stage D error-level tests fail on the planted target by
# design; run_detection only needs the check models, which dbt run builds.
detection:
	$(PY) scripts/build_planted.py
	cd medicare_dq && $(DBT) run --profiles-dir . --target clean_base
	cd medicare_dq && $(DBT) run --profiles-dir . --target planted
	$(PY) scripts/run_detection.py

# Stage D framework and automation.

# build the small committed CI fixtures (clean and planted) from the real load
fixtures:
	$(PY) scripts/build_fixtures.py

# record one check run into the persistent run-history table. Pass a dataset,
# e.g. make record-run DATASET=real  (real, clean_base or planted).
DATASET ?= real
record-run:
	$(PY) scripts/record_run.py $(DATASET)

# seed the run history with the three real runs, then build the HTML scorecard.
# Note: each call appends four new runs (the run ids are timestamp based), so the
# history grows every time you run this. That is fine: it just extends the trend.
scorecard:
	$(PY) scripts/record_run.py real
	$(PY) scripts/record_run.py clean_base
	$(PY) scripts/record_run.py planted
	$(PY) scripts/record_run.py real --no-build
	$(PY) scripts/build_scorecard.py

# build the Plotly dashboard page (docs/index.html) for GitHub Pages. Reads the
# run history, detection metrics and the covered-days split. Run after "make
# scorecard" and "make detection" so the inputs are fresh.
dashboard:
	$(PY) scripts/build_dashboard.py

# render PNG screenshots of the dashboard panels into docs/screenshots. Dev-only:
# needs playwright + chrome (see scripts/screenshot_dashboard.py). Skips cleanly
# if they are not installed, so it never breaks the build.
screenshots:
	$(PY) scripts/screenshot_dashboard.py

# run the quality gate on a fixture. Pass FIXTURE=data/fixtures/clean (exit 0) or
# FIXTURE=data/fixtures/planted (exit 1).
FIXTURE ?= data/fixtures/clean
ci-gate:
	$(PY) scripts/ci_gate.py $(FIXTURE)

# check the python style
lint:
	.venv/bin/ruff check .

# run the unit tests
test:
	.venv/bin/pytest -q

# remove the databases and dbt output (keeps the downloaded CSVs). This also
# clears the clean-base, planted and ci databases. It keeps run_history.duckdb on
# purpose so the scorecard trend is not wiped.
clean:
	rm -f data/processed/medicare.duckdb data/processed/medicare.duckdb.wal
	rm -f data/processed/medicare_clean_base.duckdb data/processed/medicare_clean_base.duckdb.wal
	rm -f data/processed/medicare_planted.duckdb data/processed/medicare_planted.duckdb.wal
	rm -f data/processed/medicare_ci.duckdb data/processed/medicare_ci.duckdb.wal
	rm -rf medicare_dq/target medicare_dq/logs medicare_dq/dbt_packages
