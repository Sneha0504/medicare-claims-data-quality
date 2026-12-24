-- Add a second identical copy of each duplicate-planted row, so its claim id now
-- appears twice with segment 1 and duplicate_keys catches it. The table name and
-- rewrite columns are filled in by scripts/build_planted.py.
insert into planted_db.{table}
select * exclude (planted_error_type) replace (
    {replace_columns}
)
from base_rows
where planted_error_type = 'duplicate'
