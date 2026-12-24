-- Load one fixture CSV into a raw table, columns as text (same shape as the real
-- load). The table name and csv path are filled in by scripts/ci_gate.py.
create or replace table {table} as
select * from read_csv('{path}', header = true, all_varchar = true)
