-- The three columns a plant rewrites: a bad_date pushes the thru date before the
-- from date, an orphan swaps in a missing beneficiary id, a payment error makes the
-- payment negative. The orphan beneficiary id is filled in by build_planted.py.
    case when planted_error_type = 'bad_date'
         then strftime(try_strptime(CLM_FROM_DT, '%Y%m%d')::date - interval '5' day, '%Y%m%d')
         else CLM_THRU_DT end as CLM_THRU_DT,
    case when planted_error_type = 'orphan'
         then '{orphan_bene_id}'
         else DESYNPUF_ID end as DESYNPUF_ID,
    case when planted_error_type = 'payment'
         then '-999.00'
         else CLM_PMT_AMT end as CLM_PMT_AMT
