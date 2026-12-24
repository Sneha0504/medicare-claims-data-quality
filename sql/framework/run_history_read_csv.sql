-- Read the committed run-history CSV back into the run_history column shape. Used
-- two ways: the scorecard reads it directly when the duckdb file is absent, and
-- record_run.py prefixes it with "insert into run_history" to re-seed a fresh
-- clone so appends extend the committed history instead of wiping it. The csv path
-- is filled in by the caller.
select
    cast(run_id as varchar)        as run_id,
    cast(run_timestamp as timestamp) as run_timestamp,
    cast(dataset_label as varchar) as dataset_label,
    cast(check_name as varchar)    as check_name,
    cast(category as varchar)      as category,
    cast(severity as varchar)      as severity,
    cast(n_offending as bigint)    as n_offending,
    cast(n_total as bigint)        as n_total,
    cast(rate as double)           as rate,
    cast(status as varchar)        as status
from read_csv_auto('{path}')
