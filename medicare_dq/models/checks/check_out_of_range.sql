-- Out of range values. Two sub rules:
--   negative Medicare payment amount (inpatient or outpatient),
--   implausible inpatient stay, meaning length of stay or covered days over 365.
-- The implausible-stay rule comes back empty on the real data (the longest stay
-- is 35 days and the most covered days is 150), so every hit here is a negative
-- payment amount.
with negative_payment as (
    select
        claim_id,
        beneficiary_id,
        claim_type,
        'negative payment amount' as reason
    from {{ ref('mart_claims') }}
    where payment_amount < 0
),

long_stay as (
    select
        claim_id,
        beneficiary_id,
        'inpatient' as claim_type,
        'implausible stay over 365 days' as reason
    from {{ ref('stg_inpatient_claims') }}
    where date_diff('day', admission_date, discharge_date) > 365
        or covered_day_count > 365
)

select
    'out_of_range' as check_name,
    claim_id,
    beneficiary_id,
    claim_type,
    reason
from (
    select * from negative_payment
    union all
    select * from long_stay
)
