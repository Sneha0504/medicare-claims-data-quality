# Findings classification (Stage B)

This classifies every quality check built in Stage B as a **real defect**,
**expected Medicare structure**, or **unresolved**, with reasoning grounded in the
real numbers. All numbers come from running the checks on the real DE-SynPUF load
(1,716,619 claims: 133,267 inpatient, 1,583,352 outpatient). Rebuild them with
`make checks`.

Reminder: the data is **synthetic** (CMS DE-SynPUF). The field meanings are the
real Medicare meanings, but the values are generated, so some findings describe how
the synthetic data was built rather than a real-world data quality problem. That is
called out where it applies.

A note on honesty: an earlier draft of this file labelled several findings as
"explained" or "expected" on reasoning that the data does not actually support. The
labels below only call something explained when a rule was tested against the
fields, and say "not testable" or "unresolved" when it was not.

## Summary table

| check | category | severity | n_offending | n_total (base) | rate | classification |
|---|---|---|---|---|---|---|
| broken_links | integrity | error | 0 | 1,716,619 | 0.0000% | no finding (validated in Stage C) |
| impossible_dates | integrity | error | 0 | 1,716,619 | 0.0000% | no finding (truly impossible dates) |
| claims_after_death | claim_logic | error | 0 | 1,716,619 | 0.0000% | no finding |
| duplicate_keys_inpatient | integrity | warn | 256 | 133,267 | 0.1921% | expected structure (synthetic artifact) |
| duplicate_keys_outpatient | integrity | warn | 43,968 | 1,583,352 | 2.7769% | expected structure (synthetic artifact) |
| out_of_window_dates | integrity | warn | 1,070 | 1,716,619 | 0.0623% | expected structure (boundary-spanning) |
| out_of_range | integrity | warn | 5,236 | 1,716,619 | 0.3050% | real defect |
| missing_required_fields | integrity | warn | 22,112 | 1,716,619 | 1.2881% | expected structure (header+line pairs) |
| orphan_segment_rows | integrity | warn | 470 | 1,583,352 | 0.0297% | unresolved |
| payment_identity_ip | claim_logic | warn | 1,459 | 128,351 | 1.1367% | synthetic convention (not a real defect) |
| payment_identity_op | claim_logic | warn | 1,513,252 | 1,583,352 | 95.5727% | synthetic artifact (check unusable on SynPUF) |
| logical_duplicates | claim_logic | warn | 494 | 1,694,037 | 0.0292% | mostly expected (coarse-key collisions), see below |
| claims_no_coverage | claim_logic | warn | 5,742 | 1,716,619 | 0.3345% | mixed: 4,684 real defect, 1,058 unresolved |
| overlapping_inpatient_stays | claim_logic | warn | 8,293 | 133,267 | 6.2228% | mixed: 7,132 suspect defect, 1,161 expected |
| outpatient_in_inpatient | claim_logic | warn | 12,431 | 1,583,352 | 0.7851% | mixed: 591 suspect defect, rest expected |
| covered_days_vs_los | inpatient_consistency | warn | 7,081 | 133,139 | 5.3185% | mixed (see below) |

The base for a rate is the set of claims the check actually tests. Most checks use
their whole claim type or all claims. Two use an applicable subset so the rate is
honest: `payment_identity_ip` uses the 128,351 in-window claims that charged a
deductible, and `covered_days_vs_los` uses the 133,139 inpatient claims that have
admission, discharge and covered-day fields. These bases are used in both the table
and the prose.

## Reasoning, one check at a time

**broken_links (0, no finding).** Every claim links to a beneficiary row. The two
samples have disjoint beneficiary ids and each claim stays inside its own sample.
Stage C plants orphan claims on purpose to measure that this check catches them.

**impossible_dates (0, no finding).** This error-level check holds only the truly
impossible rules: thru date before from date (0) and admission after discharge (0).
Both are empty, so the check is 0 on the clean load. That is deliberate: an
error-level check must not fire on clean data, so the passing CI run in Stage D is a
real pass. Claims that start in late 2007 are handled separately (see below).

**claims_after_death (0, no finding).** No claim starts after the beneficiary death
date. `mart_beneficiary` carries the death date forward across the three yearly
rows, so a death in any year is used.

**duplicate_keys_inpatient / duplicate_keys_outpatient (expected structure).** The
duplicate claim ids are not random re-entry errors; every claim id appears either
once or exactly twice, and every 2-row id is one `SEGMENT = 1` row plus one
`SEGMENT = 2` row. See the duplicate investigation section for the full evidence and
its caveats. Classified as a synthetic-data structural artifact.

**out_of_window_dates (expected structure).** 1,070 claims start outside the
2008-2010 window. All of them start in late 2007 (2007-11-27 at the earliest) and
every one ends inside the window (thru dates run 2008-01-01 to 2008-02-04). So they
are stays that span the calendar-year boundary, not bad dates. Warn level, expected.

**out_of_range (real defect).** 5,236 claims (113 inpatient, 5,123 outpatient) have
a negative Medicare payment amount (inpatient as low as -10000, outpatient -100). A
negative paid amount has no legitimate meaning on a plain claim, so a real payer
pipeline would reject or hold these. Classified as a real defect (a synthetic
artifact here, but the check is right to flag them). The implausible-stay rule
returns 0: the longest stay is 35 days and the most covered days is 150, both under
the 365-day bound.

**missing_required_fields (expected structure).** 22,112 hits are rows with a blank
from or thru date, and every one is a `SEGMENT = 2` continuation row that HAS a
`SEGMENT = 1` header row (128 inpatient + 21,984 outpatient header+line pairs). The
dates live on the segment 1 header row, so the blank dates are expected, the same
structure as the duplicate-key finding. The 470 segment-2 rows that have no header
row at all are deliberately EXCLUDED from this check and counted only in
`orphan_segment_rows` below, so the same rows are never labelled two ways.

**orphan_segment_rows (unresolved).** 470 outpatient rows are a `SEGMENT = 2`
continuation whose `SEGMENT = 1` header row is not in the data, so they are not part
of a clean header-plus-line pair. Inpatient has none. They are not clean structure
and not a random entry error, so they are left unresolved: a broken continuation row
whose header did not make it into the sample extract. These 470 rows live only here,
not in `missing_required_fields` (22,582 blank-date rows = 22,112 header+line pairs +
470 orphans).

**payment_identity_ip (synthetic convention, not a real defect).** The Part A
inpatient deductible is a fixed statutory amount per year (1024 in 2008, 1068 in
2009, 1100 in 2010). Of the 128,351 in-window claims that charged a deductible, 1,459
(1.14%) carry a deductible that does not match their from-year value. The earlier
draft guessed the deductible followed the "benefit-period year"; the data is more
specific than that. In every one of the 1,459 hits the admission year equals the
from year, and the deductible charged is the statutory amount of the THRU
(discharge) year. So these are boundary-spanning stays where the deductible follows
the thru/discharge year. In real Medicare the Part A deductible is set by when the
benefit period starts (the admission year), not the thru year, so this thru-year
behavior is a SynPUF data-generation convention, not how real claims work. It is a
stable synthetic convention and is NOT a real defect, the same spirit as the
outpatient payment finding below.

**payment_identity_op (synthetic artifact, check unusable on SynPUF).** Under Part B
the beneficiary coinsurance is normally about 20% of the Medicare allowed amount.
The check uses a simplified allowed amount of payment + coinsurance; it does not add
the Part B deductible (65,394 claims have one) or the primary-payer amount (13,741
claims have one), so it is an approximation of the real 80/20 rule. 95.57% of claims
break even this simplified identity by more than a dollar. The reason is that SynPUF
generates the payment and the coinsurance independently and rounds them to multiples
of 10, so the 80/20 arithmetic is not preserved.

This is not reclassified as "expected Medicare structure" and it is not claimed that
real claims would pass near-zero (real hospital outpatient uses APC copays and many
lab services carry no coinsurance, so a real file would not be a clean 80/20 either).
The honest finding is narrower: on SynPUF this check is **unusable**. With a 95.57%
baseline mismatch it cannot detect a small planted payment error. So the detection
test in Stage C must NOT rely on this check for payment errors; it should use a
different payment rule instead, for example the inpatient deductible identity
(`payment_identity_ip`) or a negative/zero payment rule (`out_of_range`). This is
flagged here so Stage C does not silently depend on a broken check.

**claims_no_coverage (mixed: real defect + unresolved).** 5,742 claims (531
inpatient, 5,211 outpatient) fall in a calendar year where the beneficiary's summary
row shows 0 Part A and 0 Part B coverage months. The monthly-rollup approximation
only runs one way: a yearly total of 0 Part A AND 0 Part B means no month that year
was covered, so a flagged claim is a genuine coverage gap. The approximation can only
cause MISSES (a claim in an uncovered month of an otherwise covered year), not false
alarms, so it does not excuse the flagged claims.

- 4,684 of the 5,742 have 0 Part A, 0 Part B AND 0 HMO months: no coverage of any
  kind. Classified as a **real defect** (a synthetic artifact, but a true coverage
  gap by the data).
- 1,058 still had HMO coverage months. For those the service may have been covered
  under the HMO, which this rule does not read, so they stay **unresolved**.

Recall gap to carry into Stage C: the rule requires BOTH Part A and Part B to be 0.
927 inpatient claims fall in a year with 0 Part A months; the rule catches the 531
of them that also have 0 Part B, and **misses 396** that have Part B months. A Part A
claim in a 0-Part-A year is itself suspect, so this rule under-catches inpatient
coverage gaps by design.

**overlapping_inpatient_stays (mixed: suspect defect + expected).** 8,293 inpatient
claims take part in at least one overlap with another inpatient stay for the same
beneficiary. The 4,520 overlapping pairs split into:

- boundary_touch: 660 pairs where one stay's discharge day equals the other's
  admission day. That is a normal transfer. Expected.
- strict_overlap: 3,831 pairs that share more than a single boundary day. Two
  same-patient inpatient stays should not truly overlap, so these are a **suspect
  defect**.
- identical_dates: 29 pairs with the same admission and discharge date (duplicate
  stays), also suspect.

At the claim level, 7,132 claims take part in a strict or identical overlap (the
suspect set) and 1,161 only ever touch at a boundary (expected). The check labels
each returned claim `suspect` or `boundary_touch` in its reason column, so the
classification is carried in the data, not just here.

**outpatient_in_inpatient (mixed: suspect defect + expected).** 12,431 outpatient
claims start on a date inside one of the beneficiary's inpatient stays. 845 of them
match a stay with the SAME provider, and 8,771 fall strictly inside a stay (not on
the admit or discharge day). The suspect set is the **591 claims** that are
same-provider AND strictly inside the SAME stay (the two flags holding for one
matched stay, not two different stays): under the Medicare payment-window rule a
same-provider outpatient service around an inpatient stay is normally bundled into
the inpatient claim, so a separate outpatient claim there is the unexpected case the
spec asks about. The other co-occurrences (different provider, or on an
admit/discharge boundary day) are left expected. The check labels each claim
`suspect` or `co_occurrence`.

**logical_duplicates (mostly expected, coarse-key collisions).** This is the
content-based duplicate check added for the detection test. It flags any claim
that shares the same beneficiary, claim type, from date, thru date, provider and
payment with another claim that has a DIFFERENT claim id. The exact-key
duplicate_keys checks group by claim id, so they cannot see a claim resubmitted
under a new id; this check can. On the real DE-SynPUF load it flags 494 claims (2
inpatient, 492 outpatient) in 247 pairs, every pair exactly 2 claims.

What these look like, from the evidence: of the 246 outpatient pairs, only 1 has
the same primary diagnosis (ICD9_DGNS_CD_1) on both rows. For HCPCS, 36 pairs match
on the first procedure code, but 8 of those are blank on both rows, so only 28 pairs
actually share the same real (non-blank) HCPCS code. So in 245 of 246 pairs the two claims carry different
diagnoses. That points away from a true resubmission and toward two separate
same-day services at the same provider that happen to collide on the coarse key.
The single inpatient pair is the same story: both claims share the admitting
diagnosis 78650 but carry different primary diagnoses (78659 vs 41091), so it also
looks like two distinct records, not one resubmitted. The collision is easy to hit
because SynPUF rounds every payment to a multiple of 10, so the payment match is
weak evidence. Honest classification: most of the 494 are **expected** (distinct
services colliding on a coarse key), not true duplicates.

The one exception is a single outpatient pair (claims 391132254306317 and
391262254452158) where both rows carry the same primary diagnosis (42781), the
same first HCPCS code (85610) and the same 10.00 payment. That is the only pair
whose content genuinely matches on every field we can check, so it is the one
candidate for a real double-submission. We cannot confirm it from the available
fields (there is no submission-timestamp or claim-status field to prove a
resubmission), so this pair is left **unresolved**. For the rest, we can tell the
diagnoses differ; we cannot tell from the data whether any is a genuine
double-submission versus two real visits.

The practical value of the check is shown in the detection test, not on this real
data: it catches planted resubmissions that the exact-key checks miss (see
docs/findings.md / the Stage C metrics). The real-data takeaway is that a
content-key this coarse over-flags, so in a real pipeline this check would run at
warn level and feed a review queue, not a hard failure.

## Inpatient covered days vs length of stay

Length of stay (LOS) is discharge minus admission in days; covered days is
`CLM_UTLZTN_DAY_CNT`. Of 133,139 inpatient claims with the fields to compare, 7,081
(5.32%) disagree.

The earlier draft assumed "benefit exhaustion" for every claim with covered days
below LOS. That is not tested and the data contradicts it, so it was replaced with a
real necessary-condition test. Regular Part A benefit days run out at 90 covered
hospital days, so exhaustion is only possible once the beneficiary's running total of
covered days (this stay plus earlier stays in the data) reaches 90. When that total
is computed, only **14** of the 4,815 covered-below-LOS claims reach 90; 2,767 have
no earlier covered days at all, and 3,970 have 0 covered days with a positive LOS.
So covered-below-LOS cannot be called exhaustion in general.

Honest split of the 7,081 disagreements:

| group | rule tested | count | share of disagreements |
|---|---|---|---|
| explained, same-day | admit and discharge on the same day counted as 1 utilization day | 1,365 | 19.28% |
| exhaustion possible | covered days below LOS AND running covered days have reached 90 | 14 | 0.20% |
| unexplained / not testable | everything else | 5,702 | 80.53% |

So **1,379 of 7,081 disagreements (19.47%) have a testable explanation** and **5,702
(80.53%, which is 4.28% of the 133,139 evaluated inpatient claims) do not**.

Rules we **could** test from the available fields:

- same-day admit and discharge counted as 1 utilization day (LOS = 0, covered = 1).
- the necessary condition for benefit exhaustion (running covered days >= 90). This
  is a necessary condition, not proof; it only passes 14 claims, and even those are
  not confirmed exhaustions.

Rules we **could not** test (no field for them), which sit inside the 5,702
unexplained rows:

- actual benefit-period / spell-of-illness tracking across claims.
- lifetime reserve day elections.
- leave-of-absence days during a stay.
- non-covered or denied days for medical necessity.
- the discharge-day counting convention. Of the 7,081 disagreements, 1,520 have
  covered = LOS + 1, but 1,365 of those are already the same-day group above; only
  155 of the remaining unexplained claims are a +1 offset, and 746 are +2 days or
  more. We do not auto-explain the 155 +1 claims as a discharge-day convention,
  because we cannot confirm which convention SynPUF used, so they stay unexplained.

## Duplicate claim-id investigation (entry error vs structural)

Rows-per-claim-id evidence from `check_duplicate_claim_evidence`:

| claim_type | rows_per_id | n_claim_ids | with SEGMENT 2 | SEGMENT 2 with blank dates |
|---|---|---|---|---|
| inpatient | 1 | 133,011 | 0 | 0 |
| inpatient | 2 | 128 | 128 | 128 |
| outpatient | 1 | 1,539,384 | 470 | 470 |
| outpatient | 2 | 21,984 | 21,984 | 21,984 |

What holds up:

- No claim id appears more than twice. A re-entry error would usually give a messier
  distribution (3+ copies, varied counts). Here it is only 1 or 2.
- Every 2-row id is exactly one `SEGMENT = 1` row plus one `SEGMENT = 2` row, and
  every `SEGMENT = 2` row has blank from/thru dates (the dates are on the header
  row). So claim id alone is not unique; the real key is (claim id, segment).

What weakens the clean "header plus line overflow" story (from
`check_duplicate_segment_detail`):

- The segment 2 row has a DIFFERENT provider number than the segment 1 row in
  15,574 of 21,984 outpatient pairs and 89 of 128 inpatient pairs. A true single
  claim split into a header and a line row should share the provider, so most of
  these pairs do not look like one clinical claim split in two.
- 1,217 outpatient pairs and 19 inpatient pairs have the SAME payment on both rows,
  so the "segment 2 always adds a different amount" statement is about 94% true, not
  always true.

**Conclusion: a structural 2-segment pattern, not random entry errors, but best
described as a SynPUF data-generation artifact rather than a clean clinical
header/line split.** The solid parts stand: every duplicate id is the segment set
{1, 2}, the dates sit on the segment 1 row, and (claim id, segment) is the real
unique key. But the differing providers and the occasional equal payment mean this
is how the synthetic file packs a second row, not necessarily one real claim
overflowing onto a line row. The practical lesson for the framework is unchanged:
dedupe and key on (claim id, segment), and treat the 470 header-less segment 2 rows
(the `orphan_segment_rows` check) as a separate broken case.
