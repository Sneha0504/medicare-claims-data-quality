-- Logical (content-based) duplicates. The exact-key duplicate_keys checks only
-- group by claim_id, so they miss a claim that is resubmitted under a NEW id. This
-- check looks at the content instead: it flags any claim that shares the same
-- beneficiary, claim type, from date, thru date, provider and payment with at
-- least one OTHER claim that has a different claim id. Both members of such a pair
-- are returned, because from the content alone we cannot tell which one is the
-- resubmission, so a reviewer decides.
--
-- Only claims that have both dates are compared (a blank-date segment 2 overflow
-- row has no dates to match on). On the real DE-SynPUF load this finds a small
-- number of same-content pairs; see docs/findings_classification.md for whether
-- they look like true duplicates or separate same-day services.
with claims as (
    select
        claim_id,
        beneficiary_id,
        'inpatient' as claim_type,
        claim_from_date,
        claim_thru_date,
        provider_number,
        payment_amount
    from {{ ref('stg_inpatient_claims') }}
    where claim_from_date is not null and claim_thru_date is not null

    union all

    select
        claim_id,
        beneficiary_id,
        'outpatient' as claim_type,
        claim_from_date,
        claim_thru_date,
        provider_number,
        payment_amount
    from {{ ref('stg_outpatient_claims') }}
    where claim_from_date is not null and claim_thru_date is not null
),

-- content groups that hold more than one distinct claim id
dup_groups as (
    select
        beneficiary_id,
        claim_type,
        claim_from_date,
        claim_thru_date,
        provider_number,
        payment_amount
    from claims
    group by all
    having count(distinct claim_id) > 1
)

select
    'logical_duplicates' as check_name,
    c.claim_id,
    c.beneficiary_id,
    c.claim_type,
    'same beneficiary, dates, provider and payment as another claim with a different id' as reason
from claims c
join dup_groups g
    using (beneficiary_id, claim_type, claim_from_date, claim_thru_date, provider_number, payment_amount)
