-- Read the quality check summary for run_checks.py.
select category, check_name, severity, n_offending, n_total, rate
from check_results
order by category, check_name
