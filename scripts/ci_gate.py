"""CI quality gate (Stage D).

Loads a committed fixture into a fresh DuckDB, runs the dbt checks against it, and
exits nonzero if any ERROR-level check finds anything. This is what the GitHub
Actions workflow runs on every push and on the weekly schedule.

  clean fixture   -> error-level checks all 0 -> exit 0 (green)
  planted fixture -> impossible_dates and broken_links fire -> exit 1 (red)

Usage:
  python scripts/ci_gate.py data/fixtures/clean
  python scripts/ci_gate.py data/fixtures/planted
"""

import argparse
import os
import subprocess
import sys

import duckdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CI_DB = os.path.join(ROOT, "data", "processed", "medicare_ci.duckdb")
DBT_DIR = os.path.join(ROOT, "medicare_dq")
FIXTURE_SQL = os.path.join(ROOT, "sql", "fixtures")
REPORTS_SQL = os.path.join(ROOT, "sql", "reports")

# fixture file -> raw table it loads into
FIXTURE_TABLES = {
    "raw_beneficiary.csv": "raw_beneficiary",
    "raw_inpatient.csv": "raw_inpatient",
    "raw_outpatient.csv": "raw_outpatient",
}


def read_sql(folder, name):
    with open(os.path.join(folder, name), "r", encoding="utf-8") as f:
        return f.read()


def dbt_path():
    candidate = os.path.join(os.path.dirname(sys.executable), "dbt")
    return candidate if os.path.exists(candidate) else "dbt"


def remove_db():
    for path in (CI_DB, CI_DB + ".wal"):
        if os.path.exists(path):
            os.remove(path)


def load_fixture(fixture_dir):
    os.makedirs(os.path.dirname(CI_DB), exist_ok=True)
    remove_db()
    con = duckdb.connect(CI_DB)
    for csv_name, table in FIXTURE_TABLES.items():
        path = os.path.join(fixture_dir, csv_name)
        if not os.path.exists(path):
            print(f"fixture file missing: {path}")
            sys.exit(2)
        con.execute(read_sql(FIXTURE_SQL, "load_fixture.sql").format(table=table, path=path))
    con.close()


def run_dbt(*args):
    return subprocess.run(
        [dbt_path(), *args, "--profiles-dir", ".", "--target", "ci"],
        cwd=DBT_DIR,
        check=False,
    )


def run_checks():
    # Build the models first with dbt run, so check_results always exists. We keep
    # this separate from the tests on purpose: in a single dbt build, a failing test
    # on a check model would SKIP check_results (it depends on that model), and we
    # would have nothing to read. A model build failure here is real, so we stop.
    run_res = run_dbt("run")
    if run_res.returncode != 0:
        print("dbt run failed to build the models.", flush=True)
        sys.exit(2)
    # Now run the singular check tests. dbt enforces the severity levels: the
    # error-level tests fail (non-zero) on the planted fixture. That is expected, so
    # we do not treat it as fatal here; we read check_results below and set the exit
    # code ourselves. This script is the reporting/CI layer on top of dbt's tests.
    run_dbt("test")


def read_results():
    con = duckdb.connect(CI_DB, read_only=True)
    rows = con.execute(read_sql(REPORTS_SQL, "check_results.sql")).fetchall()
    con.close()
    return rows


def main():
    parser = argparse.ArgumentParser(description="Run the dbt checks on a fixture and gate on error-level failures.")
    parser.add_argument("fixture_dir", help="folder with the three fixture CSVs")
    args = parser.parse_args()

    fixture_dir = os.path.abspath(args.fixture_dir)
    # flush so the header shows before the dbt subprocess output in CI logs
    print(f"CI gate on fixture: {fixture_dir}", flush=True)
    print("=" * 60, flush=True)

    load_fixture(fixture_dir)
    run_checks()
    rows = read_results()

    error_failures = []
    print()
    print(f"{'check':<30}{'severity':<9}{'offending':>12}{'total':>12}")
    print("-" * 63)
    for category, check_name, severity, n_off, n_total, rate in rows:
        print(f"{check_name:<30}{severity:<9}{n_off:>12,}{n_total:>12,}")
        if severity == "error" and n_off > 0:
            error_failures.append((check_name, n_off))

    print()
    if error_failures:
        print("GATE FAILED. error-level checks found problems:")
        for check_name, n_off in error_failures:
            print(f"  {check_name:<28}{n_off:>10,}")
        sys.exit(1)

    print("GATE PASSED. no error-level checks found problems.")
    sys.exit(0)


if __name__ == "__main__":
    main()
