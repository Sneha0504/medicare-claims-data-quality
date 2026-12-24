-- Row counts for the three raw tables, read by load_duckdb.py after the load.
select 'raw_beneficiary' as table_name, count(*) as n_rows from raw_beneficiary
union all
select 'raw_inpatient' as table_name, count(*) as n_rows from raw_inpatient
union all
select 'raw_outpatient' as table_name, count(*) as n_rows from raw_outpatient
