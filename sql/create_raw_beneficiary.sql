-- Load all six Beneficiary Summary CSVs (2008, 2009, 2010 for sample 1 and 2)
-- into one raw table. Everything is read as text here and the types are cleaned
-- later in dbt. The coverage year and the sample number are pulled out of the
-- file name so we do not lose them.
create or replace table raw_beneficiary as
select
    regexp_extract(filename, '_(\d{4})_Beneficiary', 1) as bene_year,
    regexp_extract(filename, '_Sample_(\d+)', 1) as src_sample,
    * exclude (filename)
from read_csv(
    'data/raw/*_Beneficiary_Summary_File_Sample_*.csv',
    header = true,
    all_varchar = true,
    filename = true
);
