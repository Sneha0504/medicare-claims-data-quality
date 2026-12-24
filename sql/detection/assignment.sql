-- Assign each base claim to at most one planted error type. A deterministic hash
-- order makes the selection reproducible without depending on any random state. For
-- near_duplicate the chosen claim is the SOURCE we copy under a new id; the copy is
-- the defect. Placeholders (hash salt and the cumulative slice boundaries) are
-- filled by scripts/build_planted.py.
create or replace temp table assignment as
with pool as (
    select 'inpatient' as claim_type, CLM_ID as claim_id from clean_ip
    union all
    select 'outpatient' as claim_type, CLM_ID as claim_id from clean_op
),
ordered as (
    select
        claim_type,
        claim_id,
        row_number() over (order by hash(claim_type || '|' || claim_id || '|' || '{salt}')) as rn
    from pool
)
select
    claim_type,
    claim_id,
    case
        when rn <= {dup_end} then 'duplicate'
        when rn <= {bad_end} then 'bad_date'
        when rn <= {orphan_end} then 'orphan'
        when rn <= {pay_end} then 'payment'
        else 'near_duplicate'
    end as planted_error_type
from ordered
where rn <= {near_end}
