"""Print the data quality check results from the DuckDB database.

Reads the check_results table and the evidence tables that dbt built and prints
them as simple tables. All numbers are read straight from the database, and every
query lives in a .sql file under sql/reports so there is no SQL inlined here.

Run `make checks` to build the models and then run this script.
"""

import os

import duckdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DB_PATH = os.path.join(ROOT, "data", "processed", "medicare.duckdb")
SQL_DIR = os.path.join(ROOT, "sql", "reports")


def read_sql(name):
    with open(os.path.join(SQL_DIR, name), "r", encoding="utf-8") as f:
        return f.read()


def print_check_results(con):
    rows = con.execute(read_sql("check_results.sql")).fetchall()

    print("Quality check results")
    print("=" * 86)
    header = f"{'check':<30}{'severity':<9}{'offending':>12}{'total':>12}{'rate':>10}"
    print(header)
    print("-" * 86)
    current_category = None
    for category, name, severity, n_off, n_total, rate in rows:
        if category != current_category:
            print(f"[{category}]")
            current_category = category
        print(f"{name:<30}{severity:<9}{n_off:>12,}{n_total:>12,}{rate:>10.4%}")
    print()


def print_covered_days(con):
    row = con.execute(read_sql("covered_days.sql")).fetchone()
    evaluated, agree, disagree, sameday, exhaustion, unexplained = row
    explained = sameday + exhaustion

    print("Covered days vs length of stay (inpatient)")
    print("=" * 86)
    print(f"inpatient claims evaluated          {evaluated:>12,}")
    print(f"covered days agree with LOS         {agree:>12,}")
    print(f"disagree                            {disagree:>12,}  ({disagree / evaluated:.2%} of evaluated)")
    print(f"  explained same-day stay           {sameday:>12,}")
    print(f"  benefit exhaustion possible       {exhaustion:>12,}  (reached 90 covered days)")
    print(f"  explained total                   {explained:>12,}  ({explained / disagree:.2%} of disagreements)")
    print(f"  unexplained / not testable        {unexplained:>12,}  ({unexplained / disagree:.2%} of disagreements)")
    print()


def print_duplicate_evidence(con):
    rows = con.execute(read_sql("duplicate_evidence.sql")).fetchall()

    print("Duplicate claim-id evidence (rows per claim id)")
    print("=" * 86)
    header = f"{'claim_type':<12}{'rows_per_id':>12}{'n_claim_ids':>14}{'with_seg2':>12}{'seg2_blank_dt':>15}"
    print(header)
    print("-" * 86)
    for claim_type, rows_per_id, n_ids, n_seg2, n_blank in rows:
        print(f"{claim_type:<12}{rows_per_id:>12}{n_ids:>14,}{n_seg2:>12,}{n_blank:>15,}")
    print()

    detail = con.execute(read_sql("duplicate_segment_detail.sql")).fetchall()
    print("Segment pairs: how clean is the header/line story")
    print("-" * 86)
    header = f"{'claim_type':<12}{'n_pairs':>12}{'diff_provider':>15}{'equal_payment':>15}"
    print(header)
    for claim_type, n_pairs, n_diff, n_eq in detail:
        print(f"{claim_type:<12}{n_pairs:>12,}{n_diff:>15,}{n_eq:>15,}")
    print()


def print_overlap_summary(con):
    rows = con.execute(read_sql("overlap_summary.sql")).fetchall()
    print("Overlapping inpatient stays (pair split)")
    print("=" * 86)
    for overlap_type, n_pairs in rows:
        print(f"  {overlap_type:<18}{n_pairs:>10,}")
    print()


def main():
    con = duckdb.connect(DB_PATH, read_only=True)
    print_check_results(con)
    print_covered_days(con)
    print_overlap_summary(con)
    print_duplicate_evidence(con)
    con.close()


if __name__ == "__main__":
    main()
