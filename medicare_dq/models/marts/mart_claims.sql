-- All claims in one table with a claim_type column so the quality checks can run
-- across both inpatient and outpatient. Only the shared fields are kept here; the
-- inpatient-only fields (dates, covered days) stay in the staging model.
select
    claim_id,
    beneficiary_id,
    src_sample,
    segment,
    'inpatient' as claim_type,
    claim_from_date,
    claim_thru_date,
    payment_amount,
    primary_payer_amount
from {{ ref('stg_inpatient_claims') }}

union all

select
    claim_id,
    beneficiary_id,
    src_sample,
    segment,
    'outpatient' as claim_type,
    claim_from_date,
    claim_thru_date,
    payment_amount,
    primary_payer_amount
from {{ ref('stg_outpatient_claims') }}
