-- Load both Inpatient Claims CSVs (sample 1 and 2) into one raw table. Columns
-- are read as text and cleaned later in dbt. The sample number comes from the
-- file name.
create or replace table raw_inpatient as
select
    regexp_extract(filename, '_Sample_(\d+)', 1) as src_sample,
    * exclude (filename)
from read_csv(
    'data/raw/*_Inpatient_Claims_Sample_*.csv',
    header = true,
    all_varchar = true,
    filename = true
);
