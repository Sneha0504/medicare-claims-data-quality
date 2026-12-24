-- Claims whose start date is outside the 2008-2010 study window. On the real data
-- all 1,070 hits start in late 2007 (2007-11-27 at the earliest) and END inside
-- the window (every thru date is between 2008-01-01 and 2008-02-04). So these are
-- stays that span the calendar-year boundary, not bad dates. This is a warn, kept
-- separate from the error-level impossible_dates check, and classified as expected
-- structure in the findings notes.
with all_claims as (
    select claim_id, beneficiary_id, 'inpatient' as claim_type, claim_from_date
    from {{ ref('stg_inpatient_claims') }}
    union all
    select claim_id, beneficiary_id, 'outpatient' as claim_type, claim_from_date
    from {{ ref('stg_outpatient_claims') }}
)

select
    'out_of_window_dates' as check_name,
    claim_id,
    beneficiary_id,
    claim_type,
    'claim start date is outside the 2008-2010 window' as reason
from all_claims
where claim_from_date is not null
    and (claim_from_date < date '2008-01-01' or claim_from_date > date '2010-12-31')
