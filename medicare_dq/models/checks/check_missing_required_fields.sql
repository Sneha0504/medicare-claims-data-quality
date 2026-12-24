-- Missing required fields: a claim with no claim id, no start date, or no end
-- date. On the real data every hit is a SEGMENT = 2 continuation row whose dates
-- live on its SEGMENT = 1 header row, so the blank dates are expected structure.
-- We EXCLUDE the 470 orphan segment-2 rows that have no header row at all (those
-- are handled on their own by check_orphan_segment_rows and classified unresolved),
-- so this check returns only the true header+line pairs (128 inpatient + 21,984
-- outpatient = 22,112) and does not double-label the orphans.
with flagged as (
    select
        claim_id,
        beneficiary_id,
        claim_type,
        segment,
        claim_from_date,
        claim_thru_date,
        count(*) over (partition by claim_type, claim_id) as rows_for_id
    from {{ ref('mart_claims') }}
)

select
    'missing_required_fields' as check_name,
    claim_id,
    beneficiary_id,
    claim_type,
    case
        when claim_id is null or claim_id = '' then 'missing claim id'
        when claim_from_date is null then 'missing claim from date'
        else 'missing claim thru date'
    end as reason
from flagged
where (
        claim_id is null
        or claim_id = ''
        or claim_from_date is null
        or claim_thru_date is null
    )
    and not (segment = 2 and rows_for_id = 1)
