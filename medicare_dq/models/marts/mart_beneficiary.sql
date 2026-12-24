-- One row per beneficiary. The summary file has a row per year (2008, 2009,
-- 2010), so we keep the most recent year's record for each person and also carry
-- the death date if it was ever filled in. The quality checks use this to find
-- claims for people who are not in the beneficiary file or claims after death.
with ranked as (
    select
        *,
        row_number() over (
            partition by beneficiary_id
            order by bene_year desc
        ) as rn,
        max(death_date) over (partition by beneficiary_id) as any_death_date
    from {{ ref('stg_beneficiary') }}
)
select
    beneficiary_id,
    bene_year as latest_year,
    src_sample,
    birth_date,
    any_death_date as death_date,
    sex_code,
    race_code,
    state_code,
    county_code,
    part_a_coverage_months,
    part_b_coverage_months,
    hmo_coverage_months,
    part_d_coverage_months
from ranked
where rn = 1
