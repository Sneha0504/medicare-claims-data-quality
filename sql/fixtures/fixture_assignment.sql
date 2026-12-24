-- Tag a few fixture claims with a planted error type so the planted fixture makes
-- the error-level checks fire. We only plant the two error-level cases we need for
-- the CI demo: bad_date (caught by impossible_dates) and orphan (caught by
-- broken_links). Everything else stays clean. Deterministic hash order, so the
-- same claims are picked every run. The salt and slice boundaries are filled in by
-- scripts/build_fixtures.py.
create or replace temp table fixture_assignment as
with pool as (
    select 'inpatient' as claim_type, CLM_ID as claim_id from fix_ip
    union all
    select 'outpatient' as claim_type, CLM_ID as claim_id from fix_op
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
        when rn <= {bad_end} then 'bad_date'
        when rn <= {orphan_end} then 'orphan'
        else null
    end as planted_error_type
from ordered
