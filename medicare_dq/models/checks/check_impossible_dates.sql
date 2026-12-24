-- Impossible dates: dates that cannot be right no matter what.
--   thru date before from date,
--   admission after discharge (inpatient only).
-- Both come back empty on the real data, so this error-level check is 0 on the
-- clean load (which is what lets the passing CI run actually pass). Claims that
-- start in late 2007 and run into 2008 are NOT impossible, just boundary-spanning,
-- so they are handled by the separate warn-level check_out_of_window_dates.
with ip as (
    select
        claim_id,
        beneficiary_id,
        'inpatient' as claim_type,
        claim_from_date,
        claim_thru_date,
        admission_date,
        discharge_date
    from {{ ref('stg_inpatient_claims') }}
),

op as (
    select
        claim_id,
        beneficiary_id,
        'outpatient' as claim_type,
        claim_from_date,
        claim_thru_date,
        cast(null as date) as admission_date,
        cast(null as date) as discharge_date
    from {{ ref('stg_outpatient_claims') }}
),

all_claims as (
    select * from ip
    union all
    select * from op
)

select
    'impossible_dates' as check_name,
    claim_id,
    beneficiary_id,
    claim_type,
    case
        when claim_thru_date < claim_from_date then 'thru date before from date'
        else 'admission after discharge'
    end as reason
from all_claims
where claim_thru_date < claim_from_date
    or admission_date > discharge_date
