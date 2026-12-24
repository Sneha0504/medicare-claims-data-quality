"""Sanity tests for the Stage C detection test.

These read the planted database and the detection metrics CSV and confirm the
plant was built correctly and the metrics are well formed. They skip themselves
if the detection step has not been run yet (make detection).
"""

import csv
import os

import duckdb
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PLANTED_DB = os.path.join(ROOT, "data", "processed", "medicare_planted.duckdb")
METRICS_CSV = os.path.join(ROOT, "outputs", "tables", "detection_metrics.csv")

# the planting rates build_planted.py uses, and how close the real planted share
# has to land to them.
TARGET_RATES = {
    "duplicate": 0.01,
    "bad_date": 0.005,
    "orphan": 0.005,
    "payment": 0.005,
    "near_duplicate": 0.005,
}
RATE_TOLERANCE = 0.0005


@pytest.fixture(scope="module")
def con():
    if not os.path.exists(PLANTED_DB):
        pytest.skip("planted database not built yet, run make detection")
    connection = duckdb.connect(PLANTED_DB, read_only=True)
    yield connection
    connection.close()


def base_claim_count(con):
    # the clean base is the planted claims minus the extra copies the plants added
    # (one per duplicate and one per near_duplicate)
    ip = con.execute("select count(*) from raw_inpatient").fetchone()[0]
    op = con.execute("select count(*) from raw_outpatient").fetchone()[0]
    extra = con.execute(
        "select count(*) from planted_ground_truth "
        "where planted_error_type in ('duplicate', 'near_duplicate')"
    ).fetchone()[0]
    return ip + op - extra


def test_planted_rates_are_close_to_target(con):
    base_n = base_claim_count(con)
    for error_type, target in TARGET_RATES.items():
        n = con.execute(
            "select count(*) from planted_ground_truth where planted_error_type = ?",
            [error_type],
        ).fetchone()[0]
        rate = n / base_n
        assert abs(rate - target) < RATE_TOLERANCE, f"{error_type} rate {rate} off target {target}"


def test_ground_truth_is_disjoint(con):
    # a claim may carry at most one planted error type
    overlaps = con.execute(
        """
        select count(*) from (
            select claim_type, claim_id
            from planted_ground_truth
            group by claim_type, claim_id
            having count(*) > 1
        )
        """
    ).fetchone()[0]
    assert overlaps == 0


def test_near_dup_sources_are_not_planted_with_another_type(con):
    # the original a near-duplicate was copied from must not itself be a planted
    # defect of some other type, or the ground truth would be ambiguous
    clashes = con.execute(
        """
        select count(*) from planted_ground_truth nd
        where nd.planted_error_type = 'near_duplicate'
          and exists (
              select 1 from planted_ground_truth other
              where other.claim_type = nd.claim_type
                and other.claim_id = nd.source_claim_id
          )
        """
    ).fetchone()[0]
    assert clashes == 0


def test_logical_duplicates_check_flags_the_planted_near_dups(con):
    # every planted near-duplicate copy should be caught by the content-based check
    planted = con.execute(
        "select count(*) from planted_ground_truth where planted_error_type = 'near_duplicate'"
    ).fetchone()[0]
    caught = con.execute(
        """
        select count(*) from planted_ground_truth g
        where g.planted_error_type = 'near_duplicate'
          and exists (
              select 1 from check_logical_duplicates c
              where c.claim_id = g.claim_id and c.claim_type = g.claim_type
          )
        """
    ).fetchone()[0]
    assert planted > 0
    assert caught == planted


def test_exact_duplicate_keys_miss_the_near_dups(con):
    # the blind spot: the exact-key checks must NOT catch the near-duplicate copies
    caught = con.execute(
        """
        select count(*) from planted_ground_truth g
        where g.planted_error_type = 'near_duplicate'
          and (
              g.claim_id in (select claim_id from check_duplicate_keys_inpatient)
              or g.claim_id in (select claim_id from check_duplicate_keys_outpatient)
          )
        """
    ).fetchone()[0]
    assert caught == 0


def test_orphan_bene_id_is_missing_from_beneficiary(con):
    # the planted orphan id must not exist, or broken_links would not fire
    n = con.execute(
        """
        select count(*) from raw_beneficiary
        where upper(trim(DESYNPUF_ID)) = 'PLANTEDORPHANXXX'
        """
    ).fetchone()[0]
    assert n == 0


def test_metrics_csv_precision_and_recall_in_range():
    if not os.path.exists(METRICS_CSV):
        pytest.skip("metrics csv not written yet, run make detection")
    with open(METRICS_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows, "metrics csv is empty"
    for row in rows:
        recall = float(row["recall"])
        assert 0.0 <= recall <= 1.0
        # precision is blank for the blind-spot rows, set for the primary rows. Both
        # the pair-level and the strict claim-level precision must be in range.
        for col in ("precision", "precision_claim_level"):
            if row[col] != "":
                value = float(row[col])
                assert 0.0 <= value <= 1.0
        assert int(row["sources_also_flagged"]) >= 0
        # tp + fn should equal the planted count for the check
        assert int(row["tp"]) + int(row["fn"]) == int(row["n_planted"])
