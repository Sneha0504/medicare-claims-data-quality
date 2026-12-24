"""Light sanity tests for the Stage B checks.

These read the DuckDB that dbt built and confirm the check summary and the
covered-days breakdown hold together. The full test suite comes in a later stage;
this is just enough to catch an obviously broken rebuild. The tests skip
themselves if the database has not been built yet.
"""

import os

import duckdb
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DB_PATH = os.path.join(ROOT, "data", "processed", "medicare.duckdb")


@pytest.fixture(scope="module")
def con():
    if not os.path.exists(DB_PATH):
        pytest.skip("database not built yet, run make all then make checks")
    connection = duckdb.connect(DB_PATH, read_only=True)
    yield connection
    connection.close()


def test_every_check_is_in_the_summary(con):
    # 16 pass/fail checks are registered, so 16 rows should come out.
    n = con.execute("select count(*) from check_results").fetchone()[0]
    assert n == 16


def test_error_level_checks_are_clean(con):
    # the error-level checks must be 0 on the clean load so the passing CI run
    # in the next stage actually passes.
    bad = con.execute(
        "select coalesce(sum(n_offending), 0) from check_results where severity = 'error'"
    ).fetchone()[0]
    assert bad == 0


def test_rates_are_between_zero_and_one(con):
    bad = con.execute(
        "select count(*) from check_results where rate < 0 or rate > 1"
    ).fetchone()[0]
    assert bad == 0


def test_offending_never_exceeds_total(con):
    bad = con.execute(
        "select count(*) from check_results where n_offending > n_total"
    ).fetchone()[0]
    assert bad == 0


def test_covered_days_breakdown_adds_up(con):
    row = con.execute(
        """
        select n_disagree, n_explained_sameday, n_exhaustion_possible, n_unexplained
        from check_covered_days_summary
        """
    ).fetchone()
    disagree, sameday, exhaustion, unexplained = row
    assert sameday + exhaustion + unexplained == disagree


def test_duplicate_ids_are_only_one_or_two_rows(con):
    # the duplicate investigation shows the structural pattern tops out at 2 rows.
    max_rows = con.execute(
        "select max(rows_per_id) from check_duplicate_claim_evidence"
    ).fetchone()[0]
    assert max_rows == 2
