-- Broken links: claims whose beneficiary id is not in the beneficiary file.
-- On the clean samples this should be about zero, because the two samples are
-- self contained and every claim links. It still matters: the planted-error test
-- in the next stage drops some beneficiaries on purpose and this check has to
-- catch the orphan claims that creates.
select
    'broken_links' as check_name,
    c.claim_id,
    c.beneficiary_id,
    c.claim_type,
    'beneficiary id not found in the beneficiary file' as reason
from {{ ref('mart_claims') }} c
where not exists (
    select 1
    from {{ ref('stg_beneficiary') }} b
    where b.beneficiary_id = c.beneficiary_id
)
