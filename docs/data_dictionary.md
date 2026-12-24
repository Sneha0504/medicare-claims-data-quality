# Data Dictionary

This lists the key fields used in Stage A, what they mean (from the CMS
DE-SynPUF Codebook), and the cleaning applied in the dbt staging models.

**The data is synthetic.** DE-SynPUF is a synthetic public use file. The field
meanings below are the real Medicare meanings, but the values are generated, not
real patient records.

Dates in the raw CSVs are text in `YYYYMMDD` form (for example `20100312`).
Empty fields are blank strings. All amounts are text like `4000.00`. The staging
models parse the dates with `try_strptime(..., '%Y%m%d')` (blank becomes NULL)
and cast the amounts with `try_cast(... as decimal(12,2))`.

## Beneficiary (raw_beneficiary -> stg_beneficiary -> mart_beneficiary)

One row per beneficiary per year (2008, 2009, 2010). The year and the sample
number are pulled from the file name during load.

| Raw column | Staging column | Meaning | Cleaning |
|---|---|---|---|
| DESYNPUF_ID | beneficiary_id | Synthetic beneficiary id (the link key to claims) | upper + trim |
| (file name) | bene_year | Coverage year 2008, 2009 or 2010 | cast to integer |
| BENE_BIRTH_DT | birth_date | Date of birth | parsed to DATE |
| BENE_DEATH_DT | death_date | Date of death, blank if still alive | parsed to DATE (blank = NULL) |
| BENE_SEX_IDENT_CD | sex_code | Sex (1 male, 2 female) | kept as code |
| BENE_RACE_CD | race_code | Race code | kept as code |
| BENE_ESRD_IND | esrd_indicator | End stage renal disease flag | kept as code |
| SP_STATE_CODE | state_code | State (SSA code) | kept as code |
| BENE_COUNTY_CD | county_code | County | kept as code |
| BENE_HI_CVRAGE_TOT_MONS | part_a_coverage_months | Months of Part A (hospital) coverage in the year, 0 to 12 | cast to integer |
| BENE_SMI_CVRAGE_TOT_MONS | part_b_coverage_months | Months of Part B (medical) coverage in the year, 0 to 12 | cast to integer |
| BENE_HMO_CVRAGE_TOT_MONS | hmo_coverage_months | Months of HMO coverage in the year | cast to integer |
| PLAN_CVRG_MOS_NUM | part_d_coverage_months | Months of Part D (drug) plan coverage | cast to integer |
| MEDREIMB_IP | medicare_reimb_inpatient | Yearly Medicare inpatient reimbursement | cast to decimal |
| BENRES_IP | bene_responsibility_inpatient | Yearly inpatient beneficiary responsibility | cast to decimal |
| MEDREIMB_OP | medicare_reimb_outpatient | Yearly Medicare outpatient reimbursement | cast to decimal |
| BENRES_OP | bene_responsibility_outpatient | Yearly outpatient beneficiary responsibility | cast to decimal |

`mart_beneficiary` collapses the yearly rows to one row per beneficiary (the most
recent year), and carries the death date forward if it was ever set.

## Inpatient claims (raw_inpatient -> stg_inpatient_claims)

| Raw column | Staging column | Meaning | Cleaning |
|---|---|---|---|
| CLM_ID | claim_id | Claim id | kept as text |
| DESYNPUF_ID | beneficiary_id | Link to the beneficiary | upper + trim |
| SEGMENT | segment | Claim segment number | cast to integer |
| CLM_FROM_DT | claim_from_date | Claim start date | parsed to DATE |
| CLM_THRU_DT | claim_thru_date | Claim end date | parsed to DATE |
| CLM_ADMSN_DT | admission_date | Inpatient admission date | parsed to DATE |
| NCH_BENE_DSCHRG_DT | discharge_date | Discharge date | parsed to DATE |
| PRVDR_NUM | provider_number | Provider id | kept as text |
| CLM_PMT_AMT | payment_amount | Amount Medicare paid on the claim | cast to decimal |
| NCH_PRMRY_PYR_CLM_PD_AMT | primary_payer_amount | Amount paid by a primary payer other than Medicare | cast to decimal |
| CLM_PASS_THRU_PER_DIEM_AMT | pass_thru_per_diem | Per diem pass through amount | cast to decimal |
| NCH_BENE_IP_DDCTBL_AMT | inpatient_deductible | Beneficiary inpatient deductible | cast to decimal |
| NCH_BENE_PTA_COINSRNC_LBLTY_AM | part_a_coinsurance | Part A coinsurance liability | cast to decimal |
| NCH_BENE_BLOOD_DDCTBL_LBLTY_AM | blood_deductible | Blood deductible liability | cast to decimal |
| CLM_UTLZTN_DAY_CNT | covered_day_count | Covered days (Medicare utilization days) | cast to integer |
| CLM_DRG_CD | drg_code | Diagnosis related group | kept as text |
| ADMTNG_ICD9_DGNS_CD | admitting_diagnosis_code | Admitting diagnosis (ICD-9) | kept as text |

## Outpatient claims (raw_outpatient -> stg_outpatient_claims)

Outpatient claims do not have admission, discharge, covered days or DRG fields.
Those are inpatient only.

| Raw column | Staging column | Meaning | Cleaning |
|---|---|---|---|
| CLM_ID | claim_id | Claim id | kept as text |
| DESYNPUF_ID | beneficiary_id | Link to the beneficiary | upper + trim |
| SEGMENT | segment | Claim segment number | cast to integer |
| CLM_FROM_DT | claim_from_date | Claim start date | parsed to DATE |
| CLM_THRU_DT | claim_thru_date | Claim end date | parsed to DATE |
| PRVDR_NUM | provider_number | Provider id | kept as text |
| CLM_PMT_AMT | payment_amount | Amount Medicare paid on the claim | cast to decimal |
| NCH_PRMRY_PYR_CLM_PD_AMT | primary_payer_amount | Amount paid by a primary payer other than Medicare | cast to decimal |
| NCH_BENE_BLOOD_DDCTBL_LBLTY_AM | blood_deductible | Blood deductible liability | cast to decimal |
| NCH_BENE_PTB_DDCTBL_AMT | part_b_deductible | Part B deductible | cast to decimal |
| NCH_BENE_PTB_COINSRNC_AMT | part_b_coinsurance | Part B coinsurance | cast to decimal |
| ADMTNG_ICD9_DGNS_CD | admitting_diagnosis_code | Admitting diagnosis (ICD-9) | kept as text |

## Fields the codebook describes that are NOT in these files

- There are no month by month coverage indicator flags (for example a buy-in flag
  per month). The beneficiary file only has the total months of coverage counts
  listed above (Part A, Part B, HMO, Part D). Coverage-month checks in later
  stages have to work from those yearly totals, not a per-month flag.
- Outpatient claims have no admission date, discharge date, covered day count or
  DRG code, so inpatient length-of-stay checks apply to inpatient only.

## mart_claims

`mart_claims` unions the inpatient and outpatient staging models and adds a
`claim_type` column (`inpatient` or `outpatient`). It keeps the fields the two
claim types share: claim_id, beneficiary_id, src_sample, segment, the from/thru
dates, payment_amount and primary_payer_amount.
