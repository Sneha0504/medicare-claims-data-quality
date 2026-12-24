-- Clean up the raw beneficiary rows: standardize the id, turn the YYYYMMDD date
-- strings into real dates, and cast the coverage months and dollar amounts to
-- numbers. One row per beneficiary per year (2008, 2009, 2010).
select
    upper(trim(desynpuf_id))                       as beneficiary_id,
    cast(bene_year as integer)                      as bene_year,
    cast(src_sample as integer)                     as src_sample,

    try_strptime(bene_birth_dt, '%Y%m%d')::date     as birth_date,
    try_strptime(bene_death_dt, '%Y%m%d')::date     as death_date,

    bene_sex_ident_cd                               as sex_code,
    bene_race_cd                                    as race_code,
    bene_esrd_ind                                   as esrd_indicator,
    sp_state_code                                   as state_code,
    bene_county_cd                                  as county_code,

    -- coverage month counts (0 to 12) for the year
    try_cast(bene_hi_cvrage_tot_mons as integer)    as part_a_coverage_months,
    try_cast(bene_smi_cvrage_tot_mons as integer)   as part_b_coverage_months,
    try_cast(bene_hmo_cvrage_tot_mons as integer)   as hmo_coverage_months,
    try_cast(plan_cvrg_mos_num as integer)          as part_d_coverage_months,

    -- yearly reimbursement totals from the summary file
    try_cast(medreimb_ip as decimal(12, 2))         as medicare_reimb_inpatient,
    try_cast(benres_ip as decimal(12, 2))           as bene_responsibility_inpatient,
    try_cast(medreimb_op as decimal(12, 2))         as medicare_reimb_outpatient,
    try_cast(benres_op as decimal(12, 2))           as bene_responsibility_outpatient
from {{ source('raw', 'raw_beneficiary') }}
