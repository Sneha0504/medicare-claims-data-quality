-- Outpatient claims whose start date falls inside one of the same beneficiary's
-- inpatient stays (between admission and discharge). This is a soft pattern check
-- (warn), because the two files are kept separately and some overlap is normal. We
-- label each outpatient claim:
--   suspect : it matches an inpatient stay with the SAME provider and its date is
--             strictly inside the stay (not the admit or discharge day). Under the
--             Medicare payment-window rule a same-provider outpatient service around
--             an inpatient stay is normally bundled into the inpatient claim, so a
--             separate outpatient claim here is the unexpected case the spec asks
--             about.
--   co_occurrence : any other date overlap (likely a different provider or an
--             admit/discharge-day service), left as expected.
-- See docs/findings_classification.md for the counts.
with matches as (
    select
        o.claim_id,
        o.beneficiary_id,
        max(case when o.provider_number = i.provider_number then 1 else 0 end) as same_provider,
        max(case
            when o.claim_from_date > i.admission_date and o.claim_from_date < i.discharge_date
            then 1 else 0 end) as strictly_inside,
        max(case
            when o.provider_number = i.provider_number
                and o.claim_from_date > i.admission_date
                and o.claim_from_date < i.discharge_date
            then 1 else 0 end) as suspect
    from {{ ref('stg_outpatient_claims') }} o
    inner join {{ ref('stg_inpatient_claims') }} i
        on i.beneficiary_id = o.beneficiary_id
        and i.admission_date is not null
        and i.discharge_date is not null
        and o.claim_from_date between i.admission_date and i.discharge_date
    where o.claim_from_date is not null
    group by o.claim_id, o.beneficiary_id
)

select
    'outpatient_in_inpatient' as check_name,
    claim_id,
    beneficiary_id,
    'outpatient' as claim_type,
    same_provider,
    strictly_inside,
    case when suspect = 1 then 'suspect' else 'co_occurrence' end as reason
from matches
