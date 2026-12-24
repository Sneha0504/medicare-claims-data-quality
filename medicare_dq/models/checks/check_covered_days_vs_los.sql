-- Inpatient covered days vs length of stay. Length of stay is discharge minus
-- admission in days. Covered days is CLM_UTLZTN_DAY_CNT (Medicare utilization
-- days). We return the claims where the two disagree and label each one only with
-- an explanation we can actually test from the fields:
--   explained_sameday     : admit and discharge on the same day, counted as 1 day
--   exhaustion_possible   : covered days are below LOS AND the beneficiary's
--                           running total of covered days (this stay plus earlier
--                           stays in the data) has reached 90, the regular Part A
--                           benefit limit. This is a necessary condition for
--                           benefit exhaustion, not proof of it.
--   unexplained           : every other disagreement. We do NOT assume benefit
--                           exhaustion for covered < LOS, because almost none of
--                           those claims reach 90 covered days (most have no
--                           earlier covered days at all).
-- docs/findings_classification.md lists the rules we could not test (lifetime
-- reserve days, leave of absence, denied days: no fields for them).
with ip as (
    select
        claim_id,
        beneficiary_id,
        admission_date,
        date_diff('day', admission_date, discharge_date) as los,
        covered_day_count as covered_days
    from {{ ref('stg_inpatient_claims') }}
    where admission_date is not null
        and discharge_date is not null
        and covered_day_count is not null
),

running as (
    select
        *,
        sum(covered_days) over (
            partition by beneficiary_id
            order by admission_date, claim_id
            rows between unbounded preceding and current row
        ) as cumulative_covered_days
    from ip
)

select
    'covered_days_vs_los' as check_name,
    claim_id,
    beneficiary_id,
    'inpatient' as claim_type,
    los,
    covered_days,
    cumulative_covered_days,
    case
        when los = 0 and covered_days = 1 then 'explained_sameday'
        when covered_days < los and cumulative_covered_days >= 90 then 'exhaustion_possible'
        else 'unexplained'
    end as reason
from running
where covered_days <> los
