-- Clean up the raw inpatient claims: standardize ids, parse the date strings and
-- cast the dollar amounts and day counts. These are the fields the quality
-- checks in the next stage will use.
select
    cast(clm_id as varchar)                              as claim_id,
    upper(trim(desynpuf_id))                             as beneficiary_id,
    cast(src_sample as integer)                          as src_sample,
    try_cast(segment as integer)                         as segment,

    try_strptime(clm_from_dt, '%Y%m%d')::date            as claim_from_date,
    try_strptime(clm_thru_dt, '%Y%m%d')::date            as claim_thru_date,
    try_strptime(clm_admsn_dt, '%Y%m%d')::date           as admission_date,
    try_strptime(nch_bene_dschrg_dt, '%Y%m%d')::date     as discharge_date,

    prvdr_num                                            as provider_number,

    try_cast(clm_pmt_amt as decimal(12, 2))              as payment_amount,
    try_cast(nch_prmry_pyr_clm_pd_amt as decimal(12, 2)) as primary_payer_amount,

    -- inpatient payment components
    try_cast(clm_pass_thru_per_diem_amt as decimal(12, 2))    as pass_thru_per_diem,
    try_cast(nch_bene_ip_ddctbl_amt as decimal(12, 2))        as inpatient_deductible,
    try_cast(nch_bene_pta_coinsrnc_lblty_am as decimal(12, 2)) as part_a_coinsurance,
    try_cast(nch_bene_blood_ddctbl_lblty_am as decimal(12, 2)) as blood_deductible,

    try_cast(clm_utlztn_day_cnt as integer)              as covered_day_count,
    clm_drg_cd                                           as drg_code,
    admtng_icd9_dgns_cd                                  as admitting_diagnosis_code
from {{ source('raw', 'raw_inpatient') }}
