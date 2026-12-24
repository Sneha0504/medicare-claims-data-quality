"""Report the planted-error detection test (Stage C).

Reads the clean-base and planted databases that build_planted.py wrote and that
dbt built the check models on, then:

  1. prints the pre-plant check counts from the clean base (should all be 0),
  2. computes precision and recall per targeted check against the planted ground
     truth and writes outputs/tables/detection_metrics.csv,
  3. prints the overall catch rate (recall over all planted defects) and overall
     precision for the resume claim.

Every number is read straight from the databases. The SQL lives in
sql/reports/preplant_counts.sql and sql/reports/detection_metrics.sql.
"""

import csv
import os

import duckdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CLEAN_DB = os.path.join(ROOT, "data", "processed", "medicare_clean_base.duckdb")
PLANTED_DB = os.path.join(ROOT, "data", "processed", "medicare_planted.duckdb")
SQL_DIR = os.path.join(ROOT, "sql", "reports")
OUT_DIR = os.path.join(ROOT, "outputs", "tables")
METRICS_CSV = os.path.join(OUT_DIR, "detection_metrics.csv")


def read_sql(name):
    with open(os.path.join(SQL_DIR, name), "r", encoding="utf-8") as f:
        return f.read()


def print_preplant():
    con = duckdb.connect(CLEAN_DB, read_only=True)
    rows = con.execute(read_sql("preplant_counts.sql")).fetchall()
    con.close()

    print("Pre-plant check counts on the clean base (should all be 0)")
    print("=" * 60)
    for check_name, n in sorted(rows):
        print(f"  {check_name:<30}{n:>8,}")
    print()
    return all(n == 0 for _, n in rows)


def write_metrics():
    con = duckdb.connect(PLANTED_DB, read_only=True)
    cur = con.execute(read_sql("detection_metrics.sql"))
    columns = [d[0] for d in cur.description]
    rows = cur.fetchall()
    con.close()

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(METRICS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        for row in rows:
            writer.writerow(row)

    print("Detection metrics per check")
    print("=" * 108)
    header = (
        f"{'check':<28}{'error':<16}{'planted':>9}{'tp':>7}{'fp':>5}{'fn':>6}"
        f"{'prec_pair':>10}{'src_flag':>9}{'prec_clm':>10}{'recall':>9}"
    )
    print(header)
    print("-" * 108)
    for (check_name, error_type, n_planted, tp, fp, fn, precision,
         recall, sources_flagged, precision_claim) in rows:
        fp_text = f"{fp:>5,}" if fp is not None else f"{'-':>5}"
        prec_text = f"{precision:>10.4f}" if precision is not None else f"{'-':>10}"
        prec_clm_text = f"{precision_claim:>10.4f}" if precision_claim is not None else f"{'-':>10}"
        print(
            f"{check_name:<28}{error_type:<16}{n_planted:>9,}{tp:>7,}{fp_text}{fn:>6,}"
            f"{prec_text}{sources_flagged:>9,}{prec_clm_text}{recall:>9.4f}"
        )
    print()
    return rows


def print_overall(rows):
    # the primary rows are the ones where a check is measured against its own target
    # (precision is set). Each planted defect is counted once there. The blind-spot
    # rows (precision null) are left out of the totals so nothing is double counted.
    primary = [r for r in rows if r[6] is not None]

    total_planted = sum(r[2] for r in primary)
    total_fp = sum(r[4] for r in primary)
    total_sources = sum(r[8] for r in primary)
    caught_with_logical = sum(r[3] for r in primary)
    # exact-key checks alone cannot see the near-duplicates, so drop the logical
    # check from the caught count while keeping every defect in the denominator
    caught_exact_only = sum(r[3] for r in primary if r[0] != "logical_duplicates")

    catch_with_logical = caught_with_logical / total_planted if total_planted else 0.0
    catch_exact_only = caught_exact_only / total_planted if total_planted else 0.0

    # pair-level precision: a flag is wrong only if it is not part of a planted pair
    pair_denom = caught_with_logical + total_fp
    precision_pair = caught_with_logical / pair_denom if pair_denom else 0.0
    # strict claim-level precision: every flagged claim must itself be a planted
    # defect. logical_duplicates also flags the original source rows, so they count
    # against precision at this grain.
    total_flagged_claims = caught_with_logical + total_fp + total_sources
    precision_claim = caught_with_logical / total_flagged_claims if total_flagged_claims else 0.0

    # how many claims logical_duplicates flags that are the original sources, not the
    # planted copy
    logical = [r for r in primary if r[0] == "logical_duplicates"]
    logical_sources = logical[0][8] if logical else 0
    logical_precision_claim = logical[0][9] if logical else None

    print("Overall (for resume claim b)")
    print("=" * 72)
    print("  Recall / catch rate (this is the headline number):")
    print(f"    planted defects                   {total_planted:>10,}")
    print(f"    caught, exact-key checks only     {caught_exact_only:>10,}  ({catch_exact_only:.2%})")
    print(f"    caught, with logical_duplicates   {caught_with_logical:>10,}  ({catch_with_logical:.2%})")
    print()
    print("  Precision depends on the grain, so both are reported:")
    print(f"    total distinct claims flagged     {total_flagged_claims:>10,}")
    print(f"    precision, pair level             {precision_pair:>10.2%}  (no flag outside a planted pair)")
    print(f"    precision, strict claim level     {precision_claim:>10.2%}  ({caught_with_logical:,}/{total_flagged_claims:,})")
    print()
    print("  Why the two precisions differ:")
    print("    logical_duplicates returns BOTH members of each content pair, so it")
    print(f"    also flags {logical_sources:,} original source claims on top of the {total_planted - caught_exact_only:,} planted")
    print("    copies. Those originals are real pair members (not random false")
    print(f"    alarms), so pair-level precision stays {precision_pair:.0%}, but at the strict claim")
    if logical_precision_claim is not None:
        print(f"    grain logical_duplicates precision is {logical_precision_claim:.0%} and the overall drops to")
        print(f"    {precision_claim:.2%}. Recall / catch rate is {catch_with_logical:.0%} either way.")
    print()
    print(f"  Nuance for the resume bullet: catch rate {catch_with_logical:.2%} with the logical-duplicate")
    print(f"  check ({catch_exact_only:.2%} with exact-key checks alone); precision {precision_pair:.0%} at the pair")
    print(f"  level and {precision_claim:.2%} at the strict claim level, because the dedup check")
    print("  returns both members of each pair for review.")
    print()


def main():
    clean = print_preplant()
    if not clean:
        print("WARNING: the clean base is not clean on every targeted check.")
        print()
    rows = write_metrics()
    print_overall(rows)
    print("Wrote", METRICS_CSV)


if __name__ == "__main__":
    main()
