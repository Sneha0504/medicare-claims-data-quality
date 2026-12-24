-- Detection metrics, run against the planted database. For each (check, planted
-- error type) probe we compare the claims the check flags to the planted ground
-- truth and compute true positives, false positives, false negatives, precision
-- and recall. Everything is at the claim grain (distinct claim id and type).
--
-- Most rows are a check measured against the error type it was designed for. Two
-- extra rows measure the exact-key duplicate_keys checks against near_duplicate:
-- these are the blind spot. A near-duplicate is the same claim resubmitted under a
-- new id, so duplicate_keys (which groups by claim id) cannot see it and its recall
-- is 0. The logical_duplicates check is the remedy and catches them.
--
-- Precision is only meaningful for a check measured against its own target, so for
-- the two blind-spot rows precision and fp are left null (the row is there to show
-- the recall gap).
--
-- Precision is reported at two grains, which matters most for logical_duplicates:
--   precision (pair level): both members of a planted pair get flagged (the
--     resubmission AND the original it copied); flagging either is counted correct,
--     so a false positive is only a flag that is not part of any planted pair. This
--     is 100% here (no flag lands outside a planted pair).
--   precision_claim_level (strict): every flagged claim must itself be a planted
--     defect. logical_duplicates also flags the original source rows, which are not
--     the planted defect, so at this grain its precision is tp / (tp + the sources
--     it also flagged) = about 50%. sources_also_flagged reports that source count.
with gt as (
    select claim_id, claim_type, planted_error_type, source_claim_id
    from planted_ground_truth
),

-- distinct claims each check flags (duplicate rows collapse)
offending as (
    select 'duplicate_keys_inpatient' as check_name, claim_id, claim_type from check_duplicate_keys_inpatient
    union
    select 'duplicate_keys_outpatient', claim_id, claim_type from check_duplicate_keys_outpatient
    union
    select 'impossible_dates', claim_id, claim_type from check_impossible_dates
    union
    select 'broken_links', claim_id, claim_type from check_broken_links
    union
    select 'out_of_range', claim_id, claim_type from check_out_of_range
    union
    select 'logical_duplicates', claim_id, claim_type from check_logical_duplicates
),

-- claims it is fair for logical_duplicates to flag: the planted copies and the
-- originals they were copied from
logical_ok as (
    select claim_id from gt where planted_error_type = 'near_duplicate'
    union
    select source_claim_id from gt where planted_error_type = 'near_duplicate'
),

-- the (check, error type, claim-type scope, is this the check's own target) probes
probes as (
    select * from (values
        ('duplicate_keys_inpatient', 'duplicate', 'inpatient', true),
        ('duplicate_keys_outpatient', 'duplicate', 'outpatient', true),
        ('impossible_dates', 'bad_date', 'all', true),
        ('broken_links', 'orphan', 'all', true),
        ('out_of_range', 'payment', 'all', true),
        ('logical_duplicates', 'near_duplicate', 'all', true),
        ('duplicate_keys_inpatient', 'near_duplicate', 'inpatient', false),
        ('duplicate_keys_outpatient', 'near_duplicate', 'outpatient', false)
    ) as t (check_name, planted_error_type, scope, is_primary)
),

scored as (
    select
        p.check_name,
        p.planted_error_type,
        p.is_primary,
        (
            select count(*) from gt
            where gt.planted_error_type = p.planted_error_type
                and (p.scope = 'all' or gt.claim_type = p.scope)
        ) as n_planted,
        (
            select count(*)
            from offending o
            join gt
                on gt.claim_id = o.claim_id
                and gt.claim_type = o.claim_type
                and gt.planted_error_type = p.planted_error_type
            where o.check_name = p.check_name
                and (p.scope = 'all' or o.claim_type = p.scope)
        ) as tp,
        (
            select count(*)
            from offending o
            where o.check_name = p.check_name
                and (p.scope = 'all' or o.claim_type = p.scope)
                and case
                    when p.check_name = 'logical_duplicates'
                        then o.claim_id not in (select claim_id from logical_ok)
                    else not exists (
                        select 1 from gt
                        where gt.claim_id = o.claim_id
                            and gt.claim_type = o.claim_type
                            and gt.planted_error_type = p.planted_error_type
                    )
                end
        ) as fp_raw,
        -- original source rows the check also flags (only logical_duplicates does;
        -- these are the other member of each planted near-duplicate pair)
        (
            select count(*)
            from offending o
            where o.check_name = p.check_name
                and (p.scope = 'all' or o.claim_type = p.scope)
                and o.claim_id in (
                    select source_claim_id from gt where planted_error_type = 'near_duplicate'
                )
        ) as sources_flagged
    from probes p
)

select
    check_name,
    planted_error_type,
    n_planted,
    tp,
    case when is_primary then fp_raw end as fp,
    n_planted - tp as fn,
    case when is_primary then round(tp * 1.0 / nullif(tp + fp_raw, 0), 4) end as precision,
    round(tp * 1.0 / nullif(n_planted, 0), 4) as recall,
    sources_flagged as sources_also_flagged,
    case when is_primary then round(tp * 1.0 / nullif(tp + fp_raw + sources_flagged, 0), 4) end as precision_claim_level
from scored
order by check_name, planted_error_type
