-- One row per planted defect. For near_duplicate the defect is the copy row (new
-- 'ND' id) and source_claim_id records the original it was copied from, so the
-- metrics can tell the two apart. For the other types the defect is the claim
-- itself and source_claim_id is null.
create or replace table planted_db.planted_ground_truth as
select
    case when planted_error_type = 'near_duplicate' then 'ND' || claim_id else claim_id end as claim_id,
    claim_type,
    planted_error_type,
    case when planted_error_type = 'near_duplicate' then claim_id else null end as source_claim_id
from assignment
