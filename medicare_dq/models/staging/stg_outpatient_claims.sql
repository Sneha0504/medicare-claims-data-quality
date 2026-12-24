-- Clean up the raw outpatient claims. Outpatient does not have admission,
-- discharge, covered days or DRG fields (those are inpatient only), so this model
-- is a bit shorter than the inpatient one.
select
    cast(clm_id as varchar)                              as claim_id,
    upper(trim(desynpuf_id))                             as beneficiary_id,
    cast(src_sample as integer)                          as src_sample,
    try_cast(segment as integer)                         as segment,

    try_strptime(clm_from_dt, '%Y%m%d')::date            as claim_from_date,
    try_strptime(clm_thru_dt, '%Y%m%d')::date            as claim_thru_date,

    prvdr_num                                            as provider_number,

    try_cast(clm_pmt_amt as decimal(12, 2))              as payment_amount,
    try_cast(nch_prmry_pyr_clm_pd_amt as decimal(12, 2)) as primary_payer_amount,

    -- outpatient payment components
    try_cast(nch_bene_blood_ddctbl_lblty_am as decimal(12, 2)) as blood_deductible,
    try_cast(nch_bene_ptb_ddctbl_amt as decimal(12, 2))       as part_b_deductible,
    try_cast(nch_bene_ptb_coinsrnc_amt as decimal(12, 2))     as part_b_coinsurance,

    admtng_icd9_dgns_cd                                  as admitting_diagnosis_code
from {{ source('raw', 'raw_outpatient') }}
