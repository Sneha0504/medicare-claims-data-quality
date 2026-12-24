-- Claims whose start date is after the beneficiary death date. None on the real
-- data. mart_beneficiary carries the death date forward across the three yearly
-- rows, so a death recorded in any year is used here.
select
    'claims_after_death' as check_name,
    c.claim_id,
    c.beneficiary_id,
    c.claim_type,
    'claim start date is after the beneficiary death date' as reason
from {{ ref('mart_claims') }} c
inner join {{ ref('mart_beneficiary') }} b
    on b.beneficiary_id = c.beneficiary_id
where b.death_date is not null
    and c.claim_from_date > b.death_date
