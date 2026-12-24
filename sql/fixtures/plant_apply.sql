-- Apply the planted-error rewrites to one fixture claims table: join on the
-- assignment, then rewrite the affected columns (same rewrite as the Stage C
-- detection test, reused from sql/detection/plant_replace.sql). Rows that were not
-- tagged keep their original values. The out/src table, claim type and rewrite
-- columns are filled in by scripts/build_fixtures.py.
create or replace temp table {out_table} as
select * exclude (planted_error_type) replace (
    {replace_columns}
)
from (
    select b.*, a.planted_error_type
    from {src_table} b
    left join fixture_assignment a
        on a.claim_type = '{claim_type}' and a.claim_id = b.CLM_ID
)
