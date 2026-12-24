-- Singular dbt test for the covered_days_vs_los check (severity warn). It selects the rows the
-- check model flags. Warn-level tests are informational: they surface a count for
-- review but do not fail the build, so real Medicare structure does not block CI.
{{ config(severity='warn') }}
select * from {{ ref('check_covered_days_vs_los') }}
