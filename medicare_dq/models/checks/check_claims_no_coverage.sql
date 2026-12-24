-- Claims in a year where the beneficiary had no coverage.
-- APPROXIMATION on the denominator side: the beneficiary file only gives yearly
-- coverage-month totals, with no per-month flag (see the data dictionary). We flag
-- a claim dated in a calendar year where that beneficiary's summary row shows 0
-- Part A and 0 Part B coverage months. Note the direction of the approximation: a
-- yearly total of 0 Part A AND 0 Part B means no month that year was covered, so a
-- flagged claim is a genuine coverage gap (the monthly rollup can only cause MISSES
-- of claims in an uncovered month of an otherwise covered year, not false alarms
-- here). We keep the hmo_coverage_months so the findings notes can separate the
-- claims that still had HMO coverage (unresolved) from those with no coverage of
-- any kind (real defect). See docs/findings_classification.md.
select
    'claims_no_coverage' as check_name,
    c.claim_id,
    c.beneficiary_id,
    c.claim_type,
    b.hmo_coverage_months,
    'claim in a year with 0 Part A and 0 Part B coverage months' as reason
from {{ ref('mart_claims') }} c
inner join {{ ref('stg_beneficiary') }} b
    on b.beneficiary_id = c.beneficiary_id
    and b.bene_year = extract(year from c.claim_from_date)
where c.claim_from_date is not null
    and b.part_a_coverage_months = 0
    and b.part_b_coverage_months = 0
