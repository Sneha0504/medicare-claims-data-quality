"""Build the planted-error detection test (Stage C).

The idea is simple. Take the real claims, cut them down to a clean subset that
already passes the checks we want to test, copy that subset, and plant known
errors into the copy at fixed rates. Because the base is clean, any violation the
checks find afterwards must come from a plant, so we can measure precision and
recall against the planted ground truth.

This script writes two DuckDB databases:

  data/processed/medicare_clean_base.duckdb  - the clean base, NO plants. Used to
      confirm the targeted checks are ~0 before planting.
  data/processed/medicare_planted.duckdb     - the clean base WITH planted errors
      plus a planted_ground_truth table.

Both databases hold raw_inpatient, raw_outpatient and raw_beneficiary in the same
all-varchar shape as the real load, so the existing dbt project runs on them
unchanged (via the clean_base and planted targets in profiles.yml).

The selection is reproducible: each base claim is ordered by a hash of its id plus
a fixed salt, so the same claims are picked every run without depending on any
random state. All of the SQL lives in sql/detection/*.sql; this script just fills
in the placeholders.
"""

import os

import duckdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REAL_DB = os.path.join(ROOT, "data", "processed", "medicare.duckdb")
CLEAN_DB = os.path.join(ROOT, "data", "processed", "medicare_clean_base.duckdb")
PLANTED_DB = os.path.join(ROOT, "data", "processed", "medicare_planted.duckdb")
SQL_DIR = os.path.join(ROOT, "sql", "detection")

# fixed seed for the plant selection. Changing this changes which claims are
# picked, but the rates stay the same.
SALT = "medicare_dq_seed_42"

# fixed planting rates (share of the clean base claims)
RATE_DUPLICATE = 0.01
RATE_BAD_DATE = 0.005
RATE_ORPHAN = 0.005
RATE_PAYMENT = 0.005
RATE_NEAR_DUPLICATE = 0.005

# the beneficiary id we point orphan claims at. It is not a real DESYNPUF_ID
# (those are 16 hex characters), so it is guaranteed to be missing from the
# beneficiary file and broken_links will flag it.
ORPHAN_BENE_ID = "PLANTEDORPHANXXX"

# we only use Sample 1 so the base is a sensible size and fast to rebuild.
BASE_SAMPLE = "1"


def load_sql(name, **params):
    """Read an sql/detection file and fill in its {placeholders}."""
    with open(os.path.join(SQL_DIR, name), "r", encoding="utf-8") as f:
        text = f.read()
    return text.format(**params) if params else text


def clean_base_sql(table, inpatient):
    """The clean-base SELECT for one raw claims table (not executed here)."""
    admission_clause = load_sql("admission_clause_inpatient.sql") if inpatient else ""
    return load_sql(
        "clean_base.sql",
        sample=BASE_SAMPLE,
        table=table,
        admission_clause=admission_clause,
    )


def replace_columns():
    """The three plant-rewrite columns, with the orphan id filled in."""
    return load_sql("plant_replace.sql", orphan_bene_id=ORPHAN_BENE_ID)


def build_clean_base(con):
    """Write the clean base (no plants) to the clean-base database."""
    con.execute(f"attach '{CLEAN_DB}' as clean_db")
    con.execute(f"create or replace table clean_db.raw_inpatient as {clean_base_sql('raw_inpatient', True)}")
    con.execute(f"create or replace table clean_db.raw_outpatient as {clean_base_sql('raw_outpatient', False)}")
    con.execute(
        "create or replace table clean_db.raw_beneficiary as "
        + load_sql("beneficiary.sql", sample=BASE_SAMPLE)
    )
    ip = con.execute("select count(*) from clean_db.raw_inpatient").fetchone()[0]
    op = con.execute("select count(*) from clean_db.raw_outpatient").fetchone()[0]
    con.execute("detach clean_db")
    return ip, op


def build_assignment(con, base_n):
    """Pick disjoint sets of base claims for each error type (reproducible)."""
    n_dup = round(RATE_DUPLICATE * base_n)
    n_bad = round(RATE_BAD_DATE * base_n)
    n_orphan = round(RATE_ORPHAN * base_n)
    n_pay = round(RATE_PAYMENT * base_n)
    n_near = round(RATE_NEAR_DUPLICATE * base_n)

    con.execute(load_sql(
        "assignment.sql",
        salt=SALT,
        dup_end=n_dup,
        bad_end=n_dup + n_bad,
        orphan_end=n_dup + n_bad + n_orphan,
        pay_end=n_dup + n_bad + n_orphan + n_pay,
        near_end=n_dup + n_bad + n_orphan + n_pay + n_near,
    ))
    return n_dup, n_bad, n_orphan, n_pay, n_near


def build_planted_claims(con, table, inpatient):
    """Write one planted raw claims table: base rows with plants, plus the copies."""
    claim_type = "inpatient" if inpatient else "outpatient"
    clean_view = "clean_ip" if inpatient else "clean_op"
    cols = replace_columns()

    con.execute(load_sql("base_rows.sql", clean_view=clean_view, claim_type=claim_type))
    con.execute(load_sql("planted_claims.sql", table=table, replace_columns=cols))
    con.execute(load_sql("planted_duplicates.sql", table=table, replace_columns=cols))
    con.execute(load_sql("planted_near_duplicates.sql", table=table))


def build_planted(con):
    """Write the planted claims, beneficiary and ground-truth tables."""
    con.execute(f"attach '{PLANTED_DB}' as planted_db")

    build_planted_claims(con, "raw_inpatient", True)
    build_planted_claims(con, "raw_outpatient", False)

    con.execute(
        "create or replace table planted_db.raw_beneficiary as "
        + load_sql("beneficiary.sql", sample=BASE_SAMPLE)
    )
    con.execute(load_sql("ground_truth.sql"))
    con.execute("detach planted_db")


def main():
    for path in (CLEAN_DB, PLANTED_DB):
        if os.path.exists(path):
            os.remove(path)
        wal = path + ".wal"
        if os.path.exists(wal):
            os.remove(wal)

    con = duckdb.connect()
    con.execute(f"attach '{REAL_DB}' as real_db (read_only)")

    # build the clean base first and report its size
    ip, op = build_clean_base(con)
    base_n = ip + op
    print("Clean base rows")
    print(f"  inpatient   {ip:>10,}")
    print(f"  outpatient  {op:>10,}")
    print(f"  total       {base_n:>10,}")

    # hold the clean base in temp tables for the plant step
    con.execute(f"create temp table clean_ip as {clean_base_sql('raw_inpatient', True)}")
    con.execute(f"create temp table clean_op as {clean_base_sql('raw_outpatient', False)}")

    n_dup, n_bad, n_orphan, n_pay, n_near = build_assignment(con, base_n)
    build_planted(con)
    con.close()

    print()
    print("Planted errors (target counts)")
    print(f"  duplicate       {n_dup:>8,}  ({n_dup / base_n:.4%})")
    print(f"  bad_date        {n_bad:>8,}  ({n_bad / base_n:.4%})")
    print(f"  orphan          {n_orphan:>8,}  ({n_orphan / base_n:.4%})")
    print(f"  payment         {n_pay:>8,}  ({n_pay / base_n:.4%})")
    print(f"  near_duplicate  {n_near:>8,}  ({n_near / base_n:.4%})")
    print()
    print("Wrote", CLEAN_DB)
    print("Wrote", PLANTED_DB)


if __name__ == "__main__":
    main()
