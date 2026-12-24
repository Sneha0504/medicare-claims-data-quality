-- One-row summary of the covered-days vs length-of-stay comparison. Used by
-- run_checks.py and the findings notes to split the disagreements into the share
-- we can explain with a testable rule and the share we cannot.
-- The running total of covered days per beneficiary is used to test the necessary
-- condition for benefit exhaustion (90 covered days). See check_covered_days_vs_los.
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
    count(*) as n_inpatient_evaluated,
    sum(case when covered_days = los then 1 else 0 end) as n_agree,
    sum(case when covered_days <> los then 1 else 0 end) as n_disagree,
    sum(case when covered_days <> los and los = 0 and covered_days = 1 then 1 else 0 end)
        as n_explained_sameday,
    sum(case
        when covered_days <> los and covered_days < los and cumulative_covered_days >= 90
        then 1 else 0 end)
        as n_exhaustion_possible,
    sum(case
        when covered_days <> los
            and not (los = 0 and covered_days = 1)
            and not (covered_days < los and cumulative_covered_days >= 90)
        then 1 else 0 end)
        as n_unexplained
from running
