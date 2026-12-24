-- The persistent run-history table. It is kept across runs (never dropped), so
-- the scorecard can show a trend. One row per check per run. record_run.py
-- appends to it; the scorecard reads from it.
create table if not exists run_history (
    run_id        varchar,
    run_timestamp timestamp,
    dataset_label varchar,
    check_name    varchar,
    category      varchar,
    severity      varchar,
    n_offending   bigint,
    n_total       bigint,
    rate          double,
    status        varchar
)
