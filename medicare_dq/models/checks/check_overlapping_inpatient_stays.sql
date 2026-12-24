-- Overlapping inpatient stays for the same beneficiary: two different inpatient
-- claims whose admission-to-discharge intervals overlap. We return each distinct
-- claim that takes part in at least one overlap and label it:
--   boundary_touch : its only overlaps are a discharge day that equals the other
--                    stay's admission day. That is a normal transfer, expected.
--   suspect        : it takes part in a real overlap (the two stays share more than
--                    a single boundary day, or have identical dates). Same-patient
--                    inpatient stays should not truly overlap, so these are suspect.
-- check_overlap_summary has the pair-level split. The suspect claims are the real
-- data quality concern here; see docs/findings_classification.md.
with stays as (
    select
        claim_id,
        beneficiary_id,
        admission_date,
        discharge_date
    from {{ ref('stg_inpatient_claims') }}
    where admission_date is not null
        and discharge_date is not null
),

pairs as (
    select
        x.claim_id,
        x.beneficiary_id,
        case
            when x.admission_date = y.admission_date and x.discharge_date = y.discharge_date
                then 'suspect'
            when x.discharge_date = y.admission_date or y.discharge_date = x.admission_date
                then 'boundary_touch'
            else 'suspect'
        end as overlap_type
    from stays x
    inner join stays y
        on x.beneficiary_id = y.beneficiary_id
        and x.claim_id <> y.claim_id
        and x.admission_date <= y.discharge_date
        and y.admission_date <= x.discharge_date
),

labelled as (
    select
        claim_id,
        beneficiary_id,
        max(case when overlap_type = 'suspect' then 1 else 0 end) as is_suspect
    from pairs
    group by claim_id, beneficiary_id
)

select
    'overlapping_inpatient_stays' as check_name,
    claim_id,
    beneficiary_id,
    'inpatient' as claim_type,
    case when is_suspect = 1 then 'suspect' else 'boundary_touch' end as reason
from labelled
