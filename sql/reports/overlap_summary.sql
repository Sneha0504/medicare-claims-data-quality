-- Read the overlapping-inpatient-stay pair split for run_checks.py.
select overlap_type, n_pairs
from check_overlap_summary
order by overlap_type
