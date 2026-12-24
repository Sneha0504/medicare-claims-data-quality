-- Evidence for the duplicate claim-id question. For each claim type it shows how
-- many claim ids have 1 row vs 2 rows, how many of the 2-row ids have a
-- SEGMENT = 2 partner, and how many of those segment-2 rows carry no from date.
-- The pattern that comes out (every duplicate is a segment 1 row plus a segment 2
-- row with blank dates) says the duplicate ids are a header-plus-line structure,
-- not accidental re-entry.
with ip_counts as (
    select
        claim_id,
        count(*) as rows_per_id,
        max(case when segment = 2 then 1 else 0 end) as has_segment_2,
        max(case when segment = 2 and claim_from_date is null then 1 else 0 end) as seg2_blank_date
    from {{ ref('stg_inpatient_claims') }}
    group by claim_id
),

op_counts as (
    select
        claim_id,
        count(*) as rows_per_id,
        max(case when segment = 2 then 1 else 0 end) as has_segment_2,
        max(case when segment = 2 and claim_from_date is null then 1 else 0 end) as seg2_blank_date
    from {{ ref('stg_outpatient_claims') }}
    group by claim_id
)

select
    'inpatient' as claim_type,
    rows_per_id,
    count(*) as n_claim_ids,
    sum(has_segment_2) as n_with_segment_2,
    sum(seg2_blank_date) as n_segment_2_blank_dates
from ip_counts
group by rows_per_id

union all

select
    'outpatient' as claim_type,
    rows_per_id,
    count(*) as n_claim_ids,
    sum(has_segment_2) as n_with_segment_2,
    sum(seg2_blank_date) as n_segment_2_blank_dates
from op_counts
group by rows_per_id
order by claim_type, rows_per_id
