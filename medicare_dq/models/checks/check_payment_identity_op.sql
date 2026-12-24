-- Outpatient payment identity (SIMPLIFIED). Under Part B the beneficiary
-- coinsurance is normally about 20 percent of the Medicare allowed amount. Here we
-- use a simplified allowed amount of payment + coinsurance only; we do NOT add the
-- Part B deductible (65,394 claims have one) or the primary-payer amount (13,741
-- claims have one), so the identity is an approximation of the real 80/20 rule.
-- We flag a claim when the coinsurance is more than a dollar away from 20 percent
-- of that simplified allowed amount.
--
-- On this synthetic data the mismatch rate is about 95.6 percent. SynPUF generates
-- the payment and the coinsurance independently and rounds them to multiples of 10,
-- so the 80/20 arithmetic is not preserved. The finding is that this check is
-- UNUSABLE on SynPUF: with a ~95.6 percent baseline mismatch it cannot detect a
-- small planted payment error, so the detection test in the next stage must use a
-- different payment rule (for example the inpatient deductible identity, or a
-- negative-payment rule), not this one.
select
    'payment_identity_op' as check_name,
    claim_id,
    beneficiary_id,
    'outpatient' as claim_type,
    'part b coinsurance is not 20 percent of the simplified allowed amount' as reason
from {{ ref('stg_outpatient_claims') }}
where payment_amount is not null
    and abs(
        coalesce(part_b_coinsurance, 0)
        - 0.20 * (payment_amount + coalesce(part_b_coinsurance, 0))
    ) > 1.0
