"""Build the small CI fixtures (Stage D).

The full DE-SynPUF download is too big and slow for GitHub Actions, and data/raw
is gitignored. So we commit two small fixtures (a few thousand rows each) under
data/fixtures. They are public synthetic data, safe to commit.

  data/fixtures/clean/    a clean sample. Error-level checks are 0, so the push CI
                          run passes (green).
  data/fixtures/planted/  the same sample with a few bad_date and orphan plants, so
                          impossible_dates and broken_links fire and the detection
                          demo fails (red).

Each fixture is three CSVs with the raw claim columns (raw_inpatient,
raw_outpatient, raw_beneficiary). ci_gate.py loads them into DuckDB and runs the
same dbt checks. The sample is deterministic (hash order), so rebuilding gives the
same fixtures. All SQL lives in sql/detection and sql/fixtures.
"""

import os

import duckdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REAL_DB = os.path.join(ROOT, "data", "processed", "medicare.duckdb")
DETECTION_SQL = os.path.join(ROOT, "sql", "detection")
FIXTURE_SQL = os.path.join(ROOT, "sql", "fixtures")
CLEAN_DIR = os.path.join(ROOT, "data", "fixtures", "clean")
PLANTED_DIR = os.path.join(ROOT, "data", "fixtures", "planted")

SALT = "medicare_dq_fixture_7"
BASE_SAMPLE = "1"

# fixture sizes (claims kept). Small on purpose so CI is fast.
N_INPATIENT = 800
N_OUTPATIENT = 2000

# plant rates for the planted fixture. Higher than the Stage C test because the
# fixture is small and we just need the error-level checks to fire.
RATE_BAD_DATE = 0.02
RATE_ORPHAN = 0.02

# a beneficiary id that is not a real 16-hex DESYNPUF_ID, so it is guaranteed
# missing from the beneficiary file and broken_links flags it.
ORPHAN_BENE_ID = "PLANTEDORPHANXXX"


def load_sql(folder, name, **params):
    with open(os.path.join(folder, name), "r", encoding="utf-8") as f:
        text = f.read()
    return text.format(**params) if params else text


def clean_base_sql(table, inpatient):
    admission_clause = load_sql(DETECTION_SQL, "admission_clause_inpatient.sql") if inpatient else ""
    return load_sql(
        DETECTION_SQL, "clean_base.sql",
        sample=BASE_SAMPLE, table=table, admission_clause=admission_clause,
    )


def limited(table, inpatient, limit):
    inner = clean_base_sql(table, inpatient)
    return load_sql(FIXTURE_SQL, "limit_wrap.sql", inner=inner, salt=SALT, limit=limit)


def export_csv(con, table, out_dir, out_name):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, out_name)
    con.execute(f"copy {table} to '{path}' (header true)")
    n = con.execute(f"select count(*) from {table}").fetchone()[0]
    return path, n


def main():
    con = duckdb.connect()
    con.execute(f"attach '{REAL_DB}' as real_db (read_only)")

    # 1. small clean sample of each claim type
    con.execute(f"create temp table fix_ip as {limited('raw_inpatient', True, N_INPATIENT)}")
    con.execute(f"create temp table fix_op as {limited('raw_outpatient', False, N_OUTPATIENT)}")
    con.execute(
        "create temp table fix_bene as "
        + load_sql(FIXTURE_SQL, "fixture_beneficiary.sql", sample=BASE_SAMPLE)
    )

    n_ip = con.execute("select count(*) from fix_ip").fetchone()[0]
    n_op = con.execute("select count(*) from fix_op").fetchone()[0]
    n_bene = con.execute("select count(*) from fix_bene").fetchone()[0]

    # 2. write the clean fixture
    export_csv(con, "fix_ip", CLEAN_DIR, "raw_inpatient.csv")
    export_csv(con, "fix_op", CLEAN_DIR, "raw_outpatient.csv")
    export_csv(con, "fix_bene", CLEAN_DIR, "raw_beneficiary.csv")

    # 3. plant a few errors and write the planted fixture
    base_n = n_ip + n_op
    n_bad = round(RATE_BAD_DATE * base_n)
    n_orphan = round(RATE_ORPHAN * base_n)
    con.execute(load_sql(
        FIXTURE_SQL, "fixture_assignment.sql",
        salt=SALT, bad_end=n_bad, orphan_end=n_bad + n_orphan,
    ))

    replace_columns = load_sql(DETECTION_SQL, "plant_replace.sql", orphan_bene_id=ORPHAN_BENE_ID)
    con.execute(load_sql(
        FIXTURE_SQL, "plant_apply.sql",
        out_table="plant_ip", src_table="fix_ip", claim_type="inpatient",
        replace_columns=replace_columns,
    ))
    con.execute(load_sql(
        FIXTURE_SQL, "plant_apply.sql",
        out_table="plant_op", src_table="fix_op", claim_type="outpatient",
        replace_columns=replace_columns,
    ))

    export_csv(con, "plant_ip", PLANTED_DIR, "raw_inpatient.csv")
    export_csv(con, "plant_op", PLANTED_DIR, "raw_outpatient.csv")
    # the planted beneficiary file is the same clean set, so the orphan id is missing
    export_csv(con, "fix_bene", PLANTED_DIR, "raw_beneficiary.csv")

    con.close()

    print("Clean fixture ->", CLEAN_DIR)
    print(f"  inpatient    {n_ip:>7,}")
    print(f"  outpatient   {n_op:>7,}")
    print(f"  beneficiary  {n_bene:>7,}")
    print()
    print("Planted fixture ->", PLANTED_DIR)
    print(f"  planted bad_date  {n_bad:>5,}  (fires impossible_dates, error level)")
    print(f"  planted orphan    {n_orphan:>5,}  (fires broken_links, error level)")


if __name__ == "__main__":
    main()
