-- Build one planted raw claims table: every clean-base row with its plant applied
-- to the three rewritten columns. The table name and rewrite columns are filled in
-- by scripts/build_planted.py.
create or replace table planted_db.{table} as
select * exclude (planted_error_type) replace (
    {replace_columns}
)
from base_rows
