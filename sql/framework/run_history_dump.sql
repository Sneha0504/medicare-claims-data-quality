-- Read the whole run-history table, newest run first. record_run.py writes this
-- out to a CSV so there is a plain-text copy of the history in the repo.
select
    run_id,
    run_timestamp,
    dataset_label,
    check_name,
    category,
    severity,
    n_offending,
    n_total,
    rate,
    status
from run_history
order by run_timestamp desc, dataset_label, category, check_name
