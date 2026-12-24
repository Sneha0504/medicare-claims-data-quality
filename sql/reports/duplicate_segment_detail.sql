-- Read the segment-pair provider and payment disclosure for run_checks.py.
select claim_type, n_pairs, n_different_provider, n_equal_payment
from check_duplicate_segment_detail
order by claim_type
