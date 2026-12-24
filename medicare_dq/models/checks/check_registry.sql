-- The list of every pass/fail check with its category, grain, severity and the
-- scope that gives its denominator. check_results left joins this, so a check that
-- currently finds nothing (broken_links, impossible_dates, claims_after_death)
-- still shows up with a 0 count and a real total. Severity is a first pass here and
-- gets refined in the framework stage. The error-level checks (broken_links,
-- impossible_dates, claims_after_death) are all 0 on the clean load, which is what
-- lets the passing CI run in the next stage actually pass.
--
-- Some checks use an applicable-subset scope so the rate is on the base the check
-- really tests: inpatient_with_los (claims with admission, discharge and covered
-- days) and inpatient_deductible_charged (in-window claims that charged a
-- deductible). Those scopes are defined in check_results.
select
    check_name,
    category,
    grain,
    severity,
    scope
from (
    values
    ('broken_links', 'integrity', 'claim', 'error', 'all_claims'),
    ('duplicate_keys_inpatient', 'integrity', 'claim', 'warn', 'inpatient'),
    ('duplicate_keys_outpatient', 'integrity', 'claim', 'warn', 'outpatient'),
    ('impossible_dates', 'integrity', 'claim', 'error', 'all_claims'),
    ('out_of_window_dates', 'integrity', 'claim', 'warn', 'all_claims'),
    ('out_of_range', 'integrity', 'claim', 'warn', 'all_claims'),
    ('missing_required_fields', 'integrity', 'claim', 'warn', 'all_claims'),
    ('orphan_segment_rows', 'integrity', 'claim', 'warn', 'outpatient'),
    ('payment_identity_ip', 'claim_logic', 'claim', 'warn', 'inpatient_deductible_charged'),
    ('payment_identity_op', 'claim_logic', 'claim', 'warn', 'outpatient'),
    ('logical_duplicates', 'claim_logic', 'claim', 'warn', 'dated_claims'),
    ('claims_after_death', 'claim_logic', 'claim', 'error', 'all_claims'),
    ('claims_no_coverage', 'claim_logic', 'claim', 'warn', 'all_claims'),
    ('overlapping_inpatient_stays', 'claim_logic', 'stay', 'warn', 'inpatient'),
    ('outpatient_in_inpatient', 'claim_logic', 'claim', 'warn', 'outpatient'),
    ('covered_days_vs_los', 'inpatient_consistency', 'claim', 'warn', 'inpatient_with_los')
) as t (check_name, category, grain, severity, scope)
