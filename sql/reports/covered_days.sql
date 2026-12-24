-- Read the covered-days vs length-of-stay breakdown for run_checks.py.
select
    n_inpatient_evaluated,
    n_agree,
    n_disagree,
    n_explained_sameday,
    n_exhaustion_possible,
    n_unexplained
from check_covered_days_summary
