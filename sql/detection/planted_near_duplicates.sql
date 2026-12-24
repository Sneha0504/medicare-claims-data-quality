-- Add a copy of each near-duplicate source under a NEW claim id ('ND' + old id),
-- keeping the same beneficiary, dates, provider and payment. This is the
-- resubmission the exact-key duplicate_keys check misses (the id differs) and only
-- the content-based logical_duplicates check catches. The table name is filled in
-- by scripts/build_planted.py.
insert into planted_db.{table}
select * exclude (planted_error_type) replace ('ND' || CLM_ID as CLM_ID)
from base_rows
where planted_error_type = 'near_duplicate'
