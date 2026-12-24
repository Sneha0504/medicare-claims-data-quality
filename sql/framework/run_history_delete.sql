-- Remove any rows already stored under a run id, so recording the same run id
-- again replaces instead of duplicating (idempotent per run_id). The run id is
-- passed as a bound parameter by record_run.py.
delete from run_history where run_id = ?
