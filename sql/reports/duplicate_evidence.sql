-- Read the rows-per-claim-id evidence for run_checks.py.
select claim_type, rows_per_id, n_claim_ids, n_with_segment_2, n_segment_2_blank_dates
from check_duplicate_claim_evidence
order by claim_type, rows_per_id
