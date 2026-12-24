"""Record one check run into the persistent run-history table (Stage D).

The checks already live in dbt and write a check_results table into whichever
database they run against. This script runs those checks against a chosen dataset
and then APPENDS one row per check into data/processed/run_history.duckdb. The
history file is kept across runs (never wiped), so the scorecard can show a trend.

Datasets (one check run each):
  real        the full real load            (dbt target dev,        medicare.duckdb)
  clean_base  the clean detection base      (dbt target clean_base, medicare_clean_base.duckdb)
  planted     the clean base with plants    (dbt target planted,    medicare_planted.duckdb)

Status rule (documented, used by the scorecard too):
  error-level check -> 'fail' when it finds anything (n_offending > 0), else 'pass'.
  warn-level check  -> always 'pass'. Warn checks are informational: they surface a
                       count for review but never block a run.

By default this rebuilds the check models first so the recorded numbers come from
a fresh run. Pass --no-build to just read the check_results already in the
database (useful when the models were just built by make checks / make detection).

Usage:
  python scripts/record_run.py real
  python scripts/record_run.py clean_base --no-build
"""

import argparse
import csv
import os
import subprocess
import sys
from datetime import datetime

import duckdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROCESSED = os.path.join(ROOT, "data", "processed")
HISTORY_DB = os.path.join(PROCESSED, "run_history.duckdb")
DBT_DIR = os.path.join(ROOT, "medicare_dq")
FRAMEWORK_SQL = os.path.join(ROOT, "sql", "framework")
REPORTS_SQL = os.path.join(ROOT, "sql", "reports")
HISTORY_CSV = os.path.join(ROOT, "outputs", "tables", "run_history.csv")

# dataset label -> (dbt target, database file)
DATASETS = {
    "real": ("dev", os.path.join(PROCESSED, "medicare.duckdb")),
    "clean_base": ("clean_base", os.path.join(PROCESSED, "medicare_clean_base.duckdb")),
    "planted": ("planted", os.path.join(PROCESSED, "medicare_planted.duckdb")),
}


def read_sql(folder, name):
    with open(os.path.join(folder, name), "r", encoding="utf-8") as f:
        return f.read()


def dbt_path():
    # dbt lives next to the python we are running (the project .venv), both locally
    # and in CI where pip installed it into the same environment.
    candidate = os.path.join(os.path.dirname(sys.executable), "dbt")
    return candidate if os.path.exists(candidate) else "dbt"


def build_checks(target):
    # We use dbt run (not dbt build) so check_results is always rebuilt. With dbt
    # build, a failing error-level test on the planted target would SKIP
    # check_results (it depends on the check models), and we would have nothing to
    # record. The severity enforcement lives in the dbt tests, exercised by
    # ci_gate.py and dbt test; here we just need the fresh numbers.
    print(f"building check models (target {target}) ...")
    subprocess.run(
        [dbt_path(), "run", "--profiles-dir", ".", "--target", target],
        cwd=DBT_DIR,
        check=True,
    )


def status_for(severity, n_offending):
    if severity == "error":
        return "fail" if n_offending > 0 else "pass"
    # warn checks are informational and never block
    return "pass"


def read_check_results(db_path):
    con = duckdb.connect(db_path, read_only=True)
    rows = con.execute(read_sql(REPORTS_SQL, "check_results.sql")).fetchall()
    con.close()
    return rows


def seed_from_csv_if_empty(con):
    # On a fresh clone the run_history.duckdb file is gitignored and so absent, but
    # the committed CSV holds the seeded runs. If the table is empty and the CSV is
    # there, load it first so our append extends the committed history instead of
    # replacing it (which would wipe the scorecard trend).
    n = con.execute("select count(*) from run_history").fetchone()[0]
    if n == 0 and os.path.exists(HISTORY_CSV):
        select_csv = read_sql(FRAMEWORK_SQL, "run_history_read_csv.sql").format(path=HISTORY_CSV)
        con.execute("insert into run_history " + select_csv)
        print(f"seeded run history from {HISTORY_CSV} (fresh clone)")


def append_run(run_id, run_ts, dataset_label, rows):
    os.makedirs(PROCESSED, exist_ok=True)
    con = duckdb.connect(HISTORY_DB)
    con.execute(read_sql(FRAMEWORK_SQL, "run_history_schema.sql"))
    seed_from_csv_if_empty(con)
    # idempotent per run_id: clear anything already stored under this run id
    con.execute(read_sql(FRAMEWORK_SQL, "run_history_delete.sql"), [run_id])
    insert_sql = read_sql(FRAMEWORK_SQL, "run_history_insert.sql")
    for category, check_name, severity, n_off, n_total, rate in rows:
        con.execute(
            insert_sql,
            [
                run_id,
                run_ts,
                dataset_label,
                check_name,
                category,
                severity,
                int(n_off),
                int(n_total),
                float(rate) if rate is not None else None,
                status_for(severity, n_off),
            ],
        )
    con.close()


def dump_history_csv():
    con = duckdb.connect(HISTORY_DB, read_only=True)
    cur = con.execute(read_sql(FRAMEWORK_SQL, "run_history_dump.sql"))
    columns = [d[0] for d in cur.description]
    rows = cur.fetchall()
    con.close()

    os.makedirs(os.path.dirname(HISTORY_CSV), exist_ok=True)
    with open(HISTORY_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Record one check run into run history.")
    parser.add_argument("dataset", choices=sorted(DATASETS.keys()))
    parser.add_argument("--run-id", default=None, help="override the run id (default is timestamp based)")
    parser.add_argument("--no-build", dest="build", action="store_false",
                        help="skip the dbt build and read the check_results already in the db")
    parser.set_defaults(build=True)
    args = parser.parse_args()

    target, db_path = DATASETS[args.dataset]

    if args.build:
        build_checks(target)

    if not os.path.exists(db_path):
        print(f"database not found: {db_path}")
        print("run make all / make detection first to build it.")
        sys.exit(1)

    now = datetime.now()
    run_id = args.run_id or f"{args.dataset}_{now.strftime('%Y%m%d_%H%M%S_%f')}"
    rows = read_check_results(db_path)
    append_run(run_id, now, args.dataset, rows)
    dump_history_csv()

    n_fail = sum(1 for (_, _, sev, n_off, _, _) in rows if status_for(sev, n_off) == "fail")
    print()
    print(f"recorded run {run_id}")
    print(f"  dataset        {args.dataset}")
    print(f"  checks stored  {len(rows)}")
    print(f"  error failures {n_fail}")
    print(f"  history db     {HISTORY_DB}")
    print(f"  history csv    {HISTORY_CSV}")


if __name__ == "__main__":
    main()
