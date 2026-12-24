# Findings memo

This memo covers what the data quality framework found, how it was measured, and
where it falls short. Every number here comes from a real run of the pipeline on
the loaded data. Rebuild the numbers with `make all` (or `make checks` and
`make detection` once the data is loaded).

**The data is synthetic.** It is CMS DE-SynPUF, a public synthetic version of
Medicare claims. The field meanings are the real Medicare meanings, but the values
are generated, not real patients. So some findings describe how the synthetic file
was built rather than a real-world data problem. That is called out where it
matters.

## The short version

- The framework runs 16 checks over 1,716,619 claims (133,267 inpatient,
  1,583,352 outpatient) linked to 687,502 beneficiary-year rows (232,747 distinct
  beneficiaries), from CMS DE-SynPUF Samples 1 and 2.
- The three error-level checks (broken links, impossible dates, claims after
  death) find nothing on the clean load, which is correct and is what lets the CI
  gate pass on clean data.
- The most useful real finding is a genuine defect: 5,236 claims carry a negative
  Medicare payment, which has no legitimate meaning.
- Two checks turned out to be mostly synthetic structure, not defects: the
  duplicate claim ids are a 2-segment packing artifact, and the outpatient payment
  identity breaks on 95.57% of claims, which makes that check unusable on SynPUF.
- The detection test (planting known errors and measuring catch rate) is the
  headline: recall is 100% once the content-based duplicate check is added, 83.33%
  with exact-key checks alone, because the exact-key checks are blind to a
  resubmitted claim under a new id.

## Method

1. Load the three CMS files into DuckDB. SQL for the raw tables is in `sql/`.
2. Clean the types in dbt staging models, union the claims into `mart_claims`, and
   collapse the beneficiary years into `mart_beneficiary`.
3. Run 16 check models. Each writes the offending claims; `check_results` rolls
   them up into one row per check with an offending count, the base it tests, and
   a rate.
4. Classify every check as a real defect, expected structure, or unresolved, with
   the reasoning grounded in the evidence (see `docs/findings_classification.md`
   for the full check-by-check argument).
5. Detection test: copy a clean subset, plant known errors at fixed rates, re-run
   the checks, and compute precision and recall against the planted ground truth.
6. Framework: the checks are dbt singular tests with severity (error or warn),
   every run is stored in a run-history table, and an HTML scorecard and a Plotly
   dashboard read from those outputs.

## Results: the 16 checks on the real load

| check | category | severity | offending | base | rate | classification |
|---|---|---|---|---|---|---|
| broken_links | integrity | error | 0 | 1,716,619 | 0.0000% | no finding |
| impossible_dates | integrity | error | 0 | 1,716,619 | 0.0000% | no finding |
| claims_after_death | claim_logic | error | 0 | 1,716,619 | 0.0000% | no finding |
| out_of_range | integrity | warn | 5,236 | 1,716,619 | 0.3050% | real defect |
| duplicate_keys_inpatient | integrity | warn | 256 | 133,267 | 0.1921% | expected structure |
| duplicate_keys_outpatient | integrity | warn | 43,968 | 1,583,352 | 2.7769% | expected structure |
| out_of_window_dates | integrity | warn | 1,070 | 1,716,619 | 0.0623% | expected structure |
| missing_required_fields | integrity | warn | 22,112 | 1,716,619 | 1.2881% | expected structure |
| orphan_segment_rows | integrity | warn | 470 | 1,583,352 | 0.0297% | unresolved |
| payment_identity_ip | claim_logic | warn | 1,459 | 128,351 | 1.1367% | expected (synthetic convention) |
| payment_identity_op | claim_logic | warn | 1,513,252 | 1,583,352 | 95.5727% | expected (synthetic artifact, check unusable) |
| logical_duplicates | claim_logic | warn | 494 | 1,694,037 | 0.0292% | mostly expected, 1 unresolved pair |
| claims_no_coverage | claim_logic | warn | 5,742 | 1,716,619 | 0.3345% | mixed: 4,684 real defect, 1,058 unresolved |
| overlapping_inpatient_stays | claim_logic | warn | 8,293 | 133,267 | 6.2228% | mixed: 7,132 suspect, 1,161 expected |
| outpatient_in_inpatient | claim_logic | warn | 12,431 | 1,583,352 | 0.7851% | mixed: 591 suspect, rest expected |
| covered_days_vs_los | inpatient_consistency | warn | 7,081 | 133,139 | 5.3185% | mixed (see below) |

The base is the set of claims a check actually tests, so the rate is honest. Most
checks use the whole claim type or all claims. Two use a smaller applicable base:
`payment_identity_ip` uses the 128,351 in-window claims that charged a deductible,
and `covered_days_vs_los` uses the 133,139 inpatient claims that have the
admission, discharge and covered-day fields.

### The one clear defect: negative payments

5,236 claims (113 inpatient, 5,123 outpatient) have a negative Medicare payment
amount (inpatient as low as -10000, outpatient -100). A negative paid amount has no
legitimate meaning on a plain claim, so a real payer pipeline would hold or reject
these. This is the finding a real data team would act on first.

### The duplicate claim ids are structure, not entry errors

No claim id appears more than twice. Every 2-row id is exactly one `SEGMENT = 1`
row plus one `SEGMENT = 2` row, and the `SEGMENT = 2` row always has blank from and
thru dates (the dates live on the segment 1 header row). So claim id alone is not
unique; the real key is (claim id, segment). That rules out random re-entry.

The clean "header plus line overflow" story does not fully hold, though: the
segment 2 row has a different provider number than the segment 1 row in 15,574 of
21,984 outpatient pairs and 89 of 128 inpatient pairs, and 1,217 outpatient pairs
have the same payment on both rows. So the honest conclusion is a SynPUF
data-generation artifact that packs a second row, not necessarily one clinical
claim split into a header and a line. The practical lesson stands: dedupe and key
on (claim id, segment), and treat the 470 header-less segment 2 rows separately
(the `orphan_segment_rows` check, left unresolved).

### The outpatient payment check is unusable on SynPUF

Under Part B, the beneficiary coinsurance is normally about 20% of the allowed
amount. The check uses a simplified allowed amount of payment plus coinsurance, so
it is already an approximation (it does not add the Part B deductible or the
primary-payer amount). On SynPUF, 95.57% of outpatient claims break even this
simplified identity by more than a dollar, because SynPUF generates the payment and
the coinsurance independently and rounds both to multiples of 10. With a 95.57%
baseline mismatch the check cannot detect a small planted payment error, so it is
unusable here. This is flagged so the detection test does not depend on it: payment
errors in the detection test are planted as negative payments and caught by
`out_of_range` instead. This is honest about the limit rather than pretending real
claims would pass a clean 80/20 (real outpatient uses APC copays and many lab
services carry no coinsurance, so a real file would not be clean 80/20 either).

### Covered days vs length of stay: most of the gap is not testable

Of 133,139 inpatient claims with the fields to compare, 7,081 (5.32%) have covered
days that disagree with length of stay. Splitting that honestly:

| group | rule tested | count | share of disagreements |
|---|---|---|---|
| explained, same-day | admit and discharge same day counted as 1 utilization day | 1,365 | 19.28% |
| exhaustion possible | covered days below LOS and running covered days reached 90 | 14 | 0.20% |
| not testable / unexplained | everything else | 5,702 | 80.53% |

So 1,379 of 7,081 disagreements (19.47%) have a rule we can test from the fields,
and 5,702 (80.53%, which is 4.28% of the evaluated inpatient claims) do not. An
earlier draft assumed benefit exhaustion for every covered-below-LOS claim; the
running-days test contradicts that, since only 14 claims even reach the 90-day
necessary condition. The rules we could not test (actual benefit-period tracking,
lifetime reserve days, leave-of-absence days, denied days, the exact discharge-day
counting convention) sit inside the 5,702 unexplained rows. We do not pretend to
explain them.

## Results: the detection test

A clean base of 842,850 claims was copied (every targeted check is 0 on it before
planting). Known errors were then planted at fixed rates:

| planted error | rate | count | caught by |
|---|---|---|---|
| exact duplicate | 1% | 8,428 | duplicate_keys |
| bad date | 0.5% | 4,214 | impossible_dates |
| orphan claim | 0.5% | 4,214 | broken_links |
| negative payment | 0.5% | 4,214 | out_of_range |
| near-duplicate (resubmission under a new id) | 0.5% | 4,214 | logical_duplicates |

Per-probe results: the four exact-match checks (impossible_dates, broken_links,
out_of_range, duplicate_keys) hit 100% precision and 100% recall against their own
planted error. The interesting result is the near-duplicate:

- The exact-key duplicate checks group by claim id, so they cannot see a claim
  resubmitted under a new id. Their recall on the near-duplicate probe is 0. That
  is the blind spot.
- The content-based `logical_duplicates` check (match on beneficiary, claim type,
  dates, provider and payment, different claim id) catches all of them: recall 100%.

Overall for the resume claim:

- Recall / catch rate: 100.00% with the logical-duplicate check in place, 83.33%
  with the exact-key checks alone (the exact-key checks are blind to the 4,214
  near-duplicates, which are about one sixth of the 25,284 planted defects because
  exact duplicates were planted at twice the rate of the other error types).
- Precision: 100% at the pair level (no flag lands outside a planted pair) and
  85.71% at the strict claim level. The two differ because `logical_duplicates`
  returns both members of each content pair, so it also flags the original claim
  each near-duplicate was copied from. Those originals are real pair members, not
  random false alarms, so pair-level precision stays 100%, but at the strict claim
  grain they count against precision.

The grain matters, so we never state a bare "100% precision". The right one-line
summary is: catch rate 100% (83.33% exact-key only), precision 100% at the pair
level and 85.71% at the strict claim level.

The real-data `logical_duplicates` run is a good reality check on this: on the real
load it flags only 494 claims (247 pairs). Of the 246 outpatient pairs, only 1 has
the same primary diagnosis on both rows, so 245 of 246 are two distinct same-day
services colliding on a coarse key, not true resubmissions. Exactly one outpatient
pair matches on every field we can check (same diagnosis, same first procedure
code, same payment) and is the one real double-submission candidate; we cannot
confirm it from the fields (there is no submission-timestamp), so it is left
unresolved. The takeaway is that a content key this coarse over-flags, so in a real
pipeline this check runs at warn level and feeds a review queue, not a hard fail.

## Assumptions

- The monthly coverage checks work from yearly coverage-month totals, because the
  file has no per-month coverage flag. A yearly total of 0 Part A and 0 Part B
  means no month that year was covered, so a flag is a real gap; the approximation
  can only cause misses, not false alarms.
- The Part A inpatient deductible is treated as the fixed statutory amount per year
  (1024 in 2008, 1068 in 2009, 1100 in 2010).
- "Impossible" dates are held to the truly impossible rules only (thru before from,
  admission after discharge), so the error-level check is clean on good data.
- The detection test plants payment errors as negative payments (caught by
  `out_of_range`) rather than relying on the outpatient payment identity, which is
  unusable on SynPUF.

## Limitations

- The data is synthetic, so the findings describe DE-SynPUF, not the live Medicare
  program. Several findings are generation artifacts and are labeled as such.
- 80.53% of the covered-days disagreements cannot be explained from the available
  fields. That is a limit of the data, not something the framework resolves.
- The outpatient payment identity check is unusable on SynPUF (95.57% baseline
  mismatch).
- The content-based duplicate check over-flags on a coarse key, so it belongs at
  warn level feeding a review queue, not as a hard failure.
- `claims_no_coverage` requires both Part A and Part B to be 0, so it under-catches
  inpatient coverage gaps: 927 inpatient claims fall in a 0-Part-A year but it
  catches only the 531 that are also 0 Part B.
