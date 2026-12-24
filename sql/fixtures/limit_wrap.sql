-- Take a clean-base selection and cut it down to a small, deterministic sample
-- for the CI fixtures. The hash order makes the same rows get picked every run.
-- The inner query, salt and limit are filled in by scripts/build_fixtures.py.
select * from (
{inner}
)
order by hash(CLM_ID || '{salt}')
limit {limit}
