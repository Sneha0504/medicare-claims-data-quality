-- Pair-level split of the overlapping inpatient stays, used by the findings notes.
-- Each unordered pair of overlapping stays for the same beneficiary is counted once
-- (claim_id < claim_id) and put in one bucket:
--   identical_dates : same admission and same discharge date
--   boundary_touch  : one stay's discharge day equals the other's admission day
--   strict_overlap  : a real overlap of more than a single boundary day
with stays as (
    select claim_id, beneficiary_id, admission_date, discharge_date
    from {{ ref('stg_inpatient_claims') }}
    where admission_date is not null
        and discharge_date is not null
),

pairs as (
    select
        case
            when x.admission_date = y.admission_date and x.discharge_date = y.discharge_date
                then 'identical_dates'
            when x.discharge_date = y.admission_date or y.discharge_date = x.admission_date
                then 'boundary_touch'
            else 'strict_overlap'
        end as overlap_type
    from stays x
    inner join stays y
        on x.beneficiary_id = y.beneficiary_id
        and x.claim_id < y.claim_id
        and x.admission_date <= y.discharge_date
        and y.admission_date <= x.discharge_date
)

select
    overlap_type,
    count(*) as n_pairs
from pairs
group by overlap_type
order by overlap_type
