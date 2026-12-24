-- Inpatient payment identity. The Part A inpatient deductible is a fixed statutory
-- amount each year: 1024 in 2008, 1068 in 2009, 1100 in 2010. We flag an inpatient
-- claim when it charged a deductible that does not match the statutory amount for
-- its start (from) year. Only claims that charged a deductible and that start
-- inside the study window are tested, so the rate is reported on that applicable
-- base of 128,351 claims (see check_results, scope inpatient_deductible_charged).
-- What the mismatches are: in every one of the 1,459 hits the admission year equals
-- the from year, and the deductible charged is the statutory amount of the THRU
-- (discharge) year, not the from year. So these are stays that span the calendar
-- year boundary and the deductible follows the thru/discharge year. This is a
-- synthetic-data convention, classified as expected in the findings notes.
select
    'payment_identity_ip' as check_name,
    claim_id,
    beneficiary_id,
    'inpatient' as claim_type,
    'inpatient deductible matches the thru year, not the from year (boundary-spanning stay)' as reason
from {{ ref('stg_inpatient_claims') }}
where inpatient_deductible is not null
    and inpatient_deductible > 0
    and extract(year from claim_from_date) in (2008, 2009, 2010)
    and inpatient_deductible <> case extract(year from claim_from_date)
        when 2008 then 1024
        when 2009 then 1068
        when 2010 then 1100
    end
