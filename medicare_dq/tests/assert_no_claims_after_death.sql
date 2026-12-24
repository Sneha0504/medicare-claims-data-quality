-- Singular dbt test for the claims_after_death check (severity error). It selects the rows the
-- check model flags, so the test fails when any offending rows exist. Error-level
-- tests must return 0 rows on real and clean data; on the planted fixture they
-- return rows, so dbt itself fails the build. This is the dbt-enforced severity
-- layer that sits under the ci_gate.py reporting layer.
{{ config(severity='error') }}
select * from {{ ref('check_claims_after_death') }}
