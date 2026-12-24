-- Extra evidence for the duplicate claim-id question, looking at the 2-row pairs
-- only. For a clean header-plus-line overflow you would expect the two rows to
-- share the provider and for the line row to add a different amount. The real data
-- is messier than that, so we report it honestly: how many pairs have a DIFFERENT
-- provider on the two rows, and how many have the SAME payment on both. This tempers
-- the "clean header/line" story toward a synthetic-data generation artifact.
with ip_pairs as (
    select
        claim_id,
        max(case when segment = 1 then provider_number end) as provider_1,
        max(case when segment = 2 then provider_number end) as provider_2,
        max(case when segment = 1 then payment_amount end) as payment_1,
        max(case when segment = 2 then payment_amount end) as payment_2
    from {{ ref('stg_inpatient_claims') }}
    where claim_id in (
        select claim_id from {{ ref('stg_inpatient_claims') }}
        group by claim_id having count(*) = 2
    )
    group by claim_id
),

op_pairs as (
    select
        claim_id,
        max(case when segment = 1 then provider_number end) as provider_1,
        max(case when segment = 2 then provider_number end) as provider_2,
        max(case when segment = 1 then payment_amount end) as payment_1,
        max(case when segment = 2 then payment_amount end) as payment_2
    from {{ ref('stg_outpatient_claims') }}
    where claim_id in (
        select claim_id from {{ ref('stg_outpatient_claims') }}
        group by claim_id having count(*) = 2
    )
    group by claim_id
)

select
    'inpatient' as claim_type,
    count(*) as n_pairs,
    sum(case when provider_1 <> provider_2 then 1 else 0 end) as n_different_provider,
    sum(case when payment_1 = payment_2 then 1 else 0 end) as n_equal_payment
from ip_pairs

union all

select
    'outpatient' as claim_type,
    count(*) as n_pairs,
    sum(case when provider_1 <> provider_2 then 1 else 0 end) as n_different_provider,
    sum(case when payment_1 = payment_2 then 1 else 0 end) as n_equal_payment
from op_pairs
order by claim_type
