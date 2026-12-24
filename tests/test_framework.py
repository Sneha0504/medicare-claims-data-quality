"""Light tests for the Stage D framework and automation.

These check that:
  - the run-history append works and is idempotent per run_id,
  - ci_gate exits 0 on the clean fixture and nonzero on the planted fixture,
  - the scorecard html is non-empty and carries real numbers read from the data.

The ci_gate tests build dbt on a fixture, so they are a bit slow but still quick
(the fixtures are tiny). They skip themselves if the fixtures are not present.
"""

import os
import subprocess
import sys

import duckdb
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PY = sys.executable
CLEAN_FIXTURE = os.path.join(ROOT, "data", "fixtures", "clean")
PLANTED_FIXTURE = os.path.join(ROOT, "data", "fixtures", "planted")
SCORECARD = os.path.join(ROOT, "docs", "scorecard.html")


def run_ci_gate(fixture_dir):
    return subprocess.run(
        [PY, os.path.join("scripts", "ci_gate.py"), fixture_dir],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_run_history_append_is_idempotent(tmp_path):
    # import the module and point it at a throwaway history db
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import record_run

    history = str(tmp_path / "hist.duckdb")
    record_run.HISTORY_DB = history
    # no csv for this test, so no fresh-clone seeding interferes
    record_run.HISTORY_CSV = str(tmp_path / "missing.csv")

    from datetime import datetime
    rows = [("integrity", "demo_check", "error", 0, 100, 0.0)]
    record_run.append_run("run_a", datetime.now(), "real", rows)
    record_run.append_run("run_b", datetime.now(), "real", rows)
    # same run id again should replace, not duplicate
    record_run.append_run("run_a", datetime.now(), "real", rows)

    con = duckdb.connect(history, read_only=True)
    n_runs = con.execute("select count(distinct run_id) from run_history").fetchone()[0]
    n_rows = con.execute("select count(*) from run_history").fetchone()[0]
    con.close()
    assert n_runs == 2
    assert n_rows == 2


def test_fresh_clone_keeps_committed_history(tmp_path):
    # Reproduce the fresh-clone case: no run_history.duckdb, but a committed csv with
    # old runs. Recording a new run must EXTEND the old history, not wipe it.
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import record_run

    history = str(tmp_path / "hist.duckdb")       # does not exist yet
    csv_path = str(tmp_path / "run_history.csv")
    record_run.HISTORY_DB = history
    record_run.HISTORY_CSV = csv_path

    # a committed csv standing in for the seeded runs
    header = ("run_id,run_timestamp,dataset_label,check_name,category,severity,"
              "n_offending,n_total,rate,status\n")
    old = ("old_run,2026-12-24 10:00:00,real,broken_links,integrity,error,0,100,0.0,pass\n"
           "old_run,2026-12-24 10:00:00,real,out_of_range,integrity,warn,5,100,0.05,pass\n")
    with open(csv_path, "w", encoding="utf-8") as f:
        f.write(header + old)

    from datetime import datetime
    rows = [("integrity", "broken_links", "error", 0, 200, 0.0)]
    record_run.append_run("new_run", datetime.now(), "clean_base", rows)

    con = duckdb.connect(history, read_only=True)
    run_ids = {r[0] for r in con.execute("select distinct run_id from run_history").fetchall()}
    con.close()
    # the old committed run must still be there alongside the new one
    assert "old_run" in run_ids
    assert "new_run" in run_ids


def test_status_rule():
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import record_run

    assert record_run.status_for("error", 5) == "fail"
    assert record_run.status_for("error", 0) == "pass"
    # warn checks are informational, always pass
    assert record_run.status_for("warn", 999) == "pass"


@pytest.mark.skipif(not os.path.isdir(CLEAN_FIXTURE), reason="clean fixture not built")
def test_ci_gate_passes_on_clean():
    result = run_ci_gate(CLEAN_FIXTURE)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "GATE PASSED" in result.stdout


@pytest.mark.skipif(not os.path.isdir(PLANTED_FIXTURE), reason="planted fixture not built")
def test_ci_gate_fails_on_planted():
    result = run_ci_gate(PLANTED_FIXTURE)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "GATE FAILED" in result.stdout
    # the two error-level checks we plant for must be the ones that fire
    assert "broken_links" in result.stdout
    assert "impossible_dates" in result.stdout


@pytest.mark.skipif(not os.path.exists(SCORECARD), reason="scorecard not built")
def test_scorecard_is_non_empty_with_real_numbers():
    with open(SCORECARD, "r", encoding="utf-8") as f:
        html = f.read()
    assert len(html) > 1000
    # the scorecard states the data is synthetic
    assert "synthetic" in html.lower()
    # at least one check name from the registry should be in the table
    assert "broken_links" in html
    # a REAL number read from the real run must appear in the page: the total claim
    # count (1,716,619) or the payment_identity_op rate (95.5727%).
    assert "1,716,619" in html or "95.5727%" in html
