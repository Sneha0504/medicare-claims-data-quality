-- Tag each clean-base row of one claim type with its planted error type (null if
-- the claim was not chosen). The clean view and claim type are filled in by
-- scripts/build_planted.py.
create or replace temp table base_rows as
select b.*, a.planted_error_type
from {clean_view} b
left join assignment a
    on a.claim_type = '{claim_type}' and a.claim_id = b.CLM_ID
