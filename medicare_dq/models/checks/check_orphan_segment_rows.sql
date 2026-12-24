-- Orphan SEGMENT = 2 rows: continuation rows whose SEGMENT = 1 header row is not
-- in the data. A clean segment claim is a segment 1 header plus a segment 2 line
-- row; these 470 outpatient rows are a segment 2 line on its own, so the header
-- did not make it into the sample extract. They carry blank from/thru dates with no
-- header to attach to. Inpatient has none of these. Classified as unresolved in the
-- findings notes (a broken continuation row, not a clean header/line pair and not a
-- random re-entry error).
with ip as (
    select claim_id, beneficiary_id, 'inpatient' as claim_type, segment
    from {{ ref('stg_inpatient_claims') }}
),

op as (
    select claim_id, beneficiary_id, 'outpatient' as claim_type, segment
    from {{ ref('stg_outpatient_claims') }}
),

all_rows as (
    select * from ip
    union all
    select * from op
)

select
    'orphan_segment_rows' as check_name,
    claim_id,
    beneficiary_id,
    claim_type,
    'segment 2 row with no segment 1 header row' as reason
from all_rows
where segment = 2
    and claim_id in (
        select claim_id from all_rows group by claim_id having count(*) = 1
    )
