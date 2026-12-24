{{ config(materialized='table') }}

-- The one summary table the rest of the framework reads. One row per check with
-- its offending count, the matching total and the rate. Offending counts come
-- from the individual check models; totals come from the staging models by scope.
-- The registry is the left side of the join so checks that find nothing still
-- appear with a 0 count.
with offending as (
    select check_name from {{ ref('check_broken_links') }}
    union all
    select check_name from {{ ref('check_duplicate_keys_inpatient') }}
    union all
    select check_name from {{ ref('check_duplicate_keys_outpatient') }}
    union all
    select check_name from {{ ref('check_impossible_dates') }}
    union all
    select check_name from {{ ref('check_out_of_window_dates') }}
    union all
    select check_name from {{ ref('check_out_of_range') }}
    union all
    select check_name from {{ ref('check_missing_required_fields') }}
    union all
    select check_name from {{ ref('check_orphan_segment_rows') }}
    union all
    select check_name from {{ ref('check_payment_identity_ip') }}
    union all
    select check_name from {{ ref('check_payment_identity_op') }}
    union all
    select check_name from {{ ref('check_logical_duplicates') }}
    union all
    select check_name from {{ ref('check_claims_after_death') }}
    union all
    select check_name from {{ ref('check_claims_no_coverage') }}
    union all
    select check_name from {{ ref('check_overlapping_inpatient_stays') }}
    union all
    select check_name from {{ ref('check_outpatient_in_inpatient') }}
    union all
    select check_name from {{ ref('check_covered_days_vs_los') }}
),

counts as (
    select
        check_name,
        count(*) as n_offending
    from offending
    group by check_name
),

totals as (
    select 'inpatient' as scope, count(*) as n_total from {{ ref('stg_inpatient_claims') }}
    union all
    select 'outpatient' as scope, count(*) as n_total from {{ ref('stg_outpatient_claims') }}
    union all
    select 'all_claims' as scope, count(*) as n_total from {{ ref('mart_claims') }}
    union all
    -- claims that have both dates, the base the logical_duplicates check compares
    select 'dated_claims' as scope, count(*) as n_total
    from {{ ref('mart_claims') }}
    where claim_from_date is not null and claim_thru_date is not null
    union all
    -- applicable-subset scopes, so these checks report the rate on the base they
    -- actually test (not the whole inpatient table)
    select 'inpatient_with_los' as scope, count(*) as n_total
    from {{ ref('stg_inpatient_claims') }}
    where admission_date is not null
        and discharge_date is not null
        and covered_day_count is not null
    union all
    select 'inpatient_deductible_charged' as scope, count(*) as n_total
    from {{ ref('stg_inpatient_claims') }}
    where inpatient_deductible is not null
        and inpatient_deductible > 0
        and extract(year from claim_from_date) in (2008, 2009, 2010)
)

select
    r.check_name,
    r.category,
    r.grain,
    r.severity,
    coalesce(c.n_offending, 0) as n_offending,
    t.n_total,
    round(coalesce(c.n_offending, 0) * 1.0 / nullif(t.n_total, 0), 6) as rate
from {{ ref('check_registry') }} r
left join counts c on c.check_name = r.check_name
left join totals t on t.scope = r.scope
order by r.category, r.check_name
