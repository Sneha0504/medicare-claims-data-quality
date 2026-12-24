-- Duplicate claim ids inside the inpatient table. Returns every row that shares
-- its claim id with another inpatient row. These line up exactly with the
-- SEGMENT = 2 overflow rows (see check_duplicate_claim_evidence and
-- docs/findings_classification.md), so this is a structural pattern, not re-entry.
select
    'duplicate_keys_inpatient' as check_name,
    claim_id,
    beneficiary_id,
    'inpatient' as claim_type,
    segment,
    'claim id appears on more than one inpatient row' as reason
from {{ ref('stg_inpatient_claims') }}
where claim_id in (
    select claim_id
    from {{ ref('stg_inpatient_claims') }}
    group by claim_id
    having count(*) > 1
)
