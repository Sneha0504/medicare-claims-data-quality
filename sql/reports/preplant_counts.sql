-- Pre-plant check counts, run against the clean-base database. Every targeted
-- check should come back 0 here, which is what makes a post-plant hit
-- attributable to a plant. Counts are at the claim grain (distinct claim id and
-- type) so a check that returns several rows per claim is not over-counted.
select 'broken_links' as check_name, count(distinct (claim_id, claim_type)) as n_offending from check_broken_links
union all
select 'impossible_dates', count(distinct (claim_id, claim_type)) from check_impossible_dates
union all
select 'duplicate_keys_inpatient', count(distinct (claim_id, claim_type)) from check_duplicate_keys_inpatient
union all
select 'duplicate_keys_outpatient', count(distinct (claim_id, claim_type)) from check_duplicate_keys_outpatient
union all
select 'out_of_range', count(distinct (claim_id, claim_type)) from check_out_of_range
union all
select 'logical_duplicates', count(distinct (claim_id, claim_type)) from check_logical_duplicates
