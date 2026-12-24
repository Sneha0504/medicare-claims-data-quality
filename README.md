# Medicare Claims Data Quality Framework

An automated, reusable data quality framework for linked Medicare claims files. It
loads the public CMS DE-SynPUF files, cleans them with dbt, runs 16 integrity and
claim-logic checks, measures how well those checks catch errors planted on purpose,
and separates real defects from normal Medicare structure. The output is a quality
scorecard and a published dashboard.

**The data is synthetic.** DE-SynPUF is a synthetic version of Medicare claims that
CMS built so people can learn the file structure without touching real patient
data. The field meanings are the real Medicare meanings, but the values are
generated, so the findings here describe the synthetic data, not the real Medicare
program. Several findings are generation artifacts, and they are labeled as such.

## What it finds

- **1,716,619 claims** checked (133,267 inpatient, 1,583,352 outpatient), linked to
  687,502 beneficiary-year rows (232,747 distinct beneficiaries), from CMS DE-SynPUF
  Samples 1 and 2.
- **5,236 claims with a negative payment**, the one clear real defect.
- **Detection test:** catch rate (recall) **100%** with the content-based duplicate
  check (83.33% with exact-key checks alone), precision **100% at the pair level**
  and **85.71% at the strict claim level**.
- **5.32% of inpatient claims** have covered days that disagree with length of stay;
  only 19.47% of that gap has a rule we can test, 80.53% is not testable from the
  fields.

Full reasoning is in [docs/findings.md](docs/findings.md) and the check-by-check
classification is in [docs/findings_classification.md](docs/findings_classification.md).

## Dashboard and scorecard

- Dashboard (Plotly, published as HTML on GitHub Pages): [docs/index.html](docs/index.html)
- Quality scorecard (pass rates and trend): [docs/scorecard.html](docs/scorecard.html)
- Findings memo (rendered): [docs/findings.html](docs/findings.html) (source: [docs/findings.md](docs/findings.md))

Tool note: the dashboard is built with **Plotly**. Tableau Public was not used
because it needs a manual account and upload step, so a static Plotly page on GitHub
Pages is the reproducible option.

To publish it, enable GitHub Pages with **Deploy from a branch**, branch `main`,
folder `/docs`. The dashboard entry page is `docs/index.html`, and it links the
scorecard and the rendered findings memo. A `docs/.nojekyll` file is included so
Pages serves the static files as is. After you push and enable Pages, the dashboard
is live at your Pages URL.

### Dashboard screenshots

So you can see the dashboard without running it:

Check results on the real load, colored by classification:

![Check overview](docs/screenshots/01_check_overview.png)

Inpatient covered days vs length of stay, the testable vs not-testable split:

![Covered days split](docs/screenshots/02_covered_days.png)

Detection test, recall and precision per planted-error probe (note the near-duplicate
blind spot and the logical-duplicate remedy):

![Detection test](docs/screenshots/03_detection.png)

Run history, error-level failures per run:

![Run trend](docs/screenshots/04_run_trend.png)

## Architecture

```
CMS DE-SynPUF CSVs
   -> DuckDB raw tables            (sql/, scripts/load_duckdb.py)
   -> dbt staging models           (clean types)            medicare_dq/models/staging
   -> dbt mart models              (mart_claims, mart_beneficiary)
   -> 16 dbt check models          (one per check)          medicare_dq/models/checks
   -> check_results summary        (count, base, rate per check)
   -> 16 dbt singular tests        (severity error / warn)  medicare_dq/tests
   -> run_history table            (every run stored)
   -> scorecard.html + index.html  (scorecard + Plotly dashboard)
```

- **DuckDB + dbt (dbt-duckdb)** for the pipeline. All SQL lives in `.sql` files.
- **Severity is dbt-enforced:** each check is a singular test. The three error-level
  tests (broken links, impossible dates, claims after death) fail the build if they
  fire; the warn-level tests are informational.
- **Run history:** every check run is written to `run_history` so the scorecard can
  show a pass-rate and a trend across runs.
- **Detection test:** `scripts/build_planted.py` copies a clean subset and plants
  known errors; `scripts/run_detection.py` computes precision and recall per check.
- **CI:** two GitHub Actions workflows (see below).
- **Dashboard:** `scripts/build_dashboard.py` reads the outputs and writes
  `docs/index.html` with Plotly.

## How to run

You need Python 3.12. Everything runs from the repo root with pinned requirements.

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make all
```

`make all` runs the whole thing end to end:

```
download -> load -> dbt -> checks -> detection -> scorecard -> dashboard
```

1. `make download` scrapes the CMS sample pages and downloads/unzips the CSVs into
   `data/raw`. It is idempotent and skips files already there. **If the network is
   blocked**, it prints the exact CMS pages to open and the folder to drop the files
   in, then exits cleanly. In that case, download these and place them in `data/raw`,
   then rerun `make all`:
   - DE-SynPUF Sample 1 and Sample 2 pages (linked from the download script output)
   - each sample's 2008/2009/2010 Beneficiary Summary files, the 2008-2010 Inpatient
     Claims, and the 2008-2010 Outpatient Claims
2. `make load` loads the CSVs into `data/processed/medicare.duckdb`.
3. `make dbt` builds the dbt staging, mart and check models and runs the tests.
4. `make checks` prints the quality summary.
5. `make detection` builds the clean-base and planted databases and writes the
   precision/recall metrics.
6. `make scorecard` records the runs and builds `docs/scorecard.html`.
7. `make dashboard` builds the Plotly `docs/index.html` and `docs/findings.html`.

Note: `make scorecard` (which `make all` calls) appends four new runs to the
committed `outputs/tables/run_history.csv` each time, so the history grows by design
(a full `make all` takes it from 4 runs to 8). That just extends the scorecard and
dashboard trend; it does not change any check result.

Other targets:

- `make test` runs the unit tests (`.venv/bin/pytest`).
- `make lint` runs ruff.
- `make screenshots` renders the dashboard PNGs into `docs/screenshots` (dev-only,
  needs playwright + chrome; it skips cleanly if they are not installed).
- `make ci-gate FIXTURE=data/fixtures/clean` runs the quality gate on the committed
  clean fixture (exit 0); `FIXTURE=data/fixtures/planted` runs it on the planted
  fixture (exit 1).

## Continuous integration

Two workflows in `.github/workflows`:

- `ci.yml` (data-quality-ci): runs the quality gate on the committed clean fixture
  on every push and once a week (Monday 06:00 UTC). The clean fixture has no
  error-level problems, so this run passes (green). It also rebuilds the scorecard
  from the committed run history and uploads it as a build artifact.
- `detection-demo.yml`: runs the same gate on the planted fixture, which has known
  bad dates and orphan claims, so the error-level checks fire and the run fails
  (red) on purpose. It is run by hand from the Actions tab. This is the real passing
  run and the real failing run the project calls for.

These runs appear on GitHub after you push the repo.

## Unit tests

`tests/` has pytest coverage for the key checks (`test_checks.py`), the detection
metrics (`test_detection.py`) and the framework and run history (`test_framework.py`).
Run them with `make test`.

## Layout

```
scripts/download_data.py      download and unzip the CMS CSVs
scripts/load_duckdb.py        load the CSVs into DuckDB
scripts/run_checks.py         print the quality summary
scripts/build_planted.py      copy a clean subset and plant known errors
scripts/run_detection.py      precision/recall of the checks vs the planted errors
scripts/record_run.py         write one check run into run_history
scripts/build_scorecard.py    build docs/scorecard.html
scripts/build_dashboard.py    build docs/index.html (Plotly dashboard)
scripts/screenshot_dashboard.py  render the dashboard PNGs (dev-only)
sql/                          raw-table and report SQL
medicare_dq/                  the dbt project (staging, marts, checks, tests)
docs/                         data dictionary, findings, classification, scorecard, dashboard
tests/                        unit tests
data/raw/                     downloaded CSVs (not committed)
data/processed/               the DuckDB databases (not committed)
outputs/tables/               committed run history and detection metrics (CSV)
```
