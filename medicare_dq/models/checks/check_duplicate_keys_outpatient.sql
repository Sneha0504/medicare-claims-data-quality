-- Duplicate claim ids inside the outpatient table. Same idea as the inpatient
-- version: every hit is a SEGMENT = 2 continuation row, so this is structural.
select
    'duplicate_keys_outpatient' as check_name,
    claim_id,
    beneficiary_id,
    'outpatient' as claim_type,
    segment,
    'claim id appears on more than one outpatient row' as reason
from {{ ref('stg_outpatient_claims') }}
where claim_id in (
    select claim_id
    from {{ ref('stg_outpatient_claims') }}
    group by claim_id
    having count(*) > 1
)
