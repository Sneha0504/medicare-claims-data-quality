# Resume claims, tested against the real results

Each bullet below was checked against a real run of the pipeline. Verdicts are
TRUE, PARTLY TRUE (with what to change), or FALSE. Numbers are the real ones from
the build. The data is synthetic CMS DE-SynPUF, which the findings describe.

## (a) The framework

> Built an automated data quality framework in SQL and dbt for a linked
> three-table Medicare claims dataset of about 1,716,619 claims, checking broken
> links, duplicate keys, impossible dates, and payment and coverage logic.

**TRUE.**

- 1,716,619 claims (133,267 inpatient, 1,583,352 outpatient) linked to 687,502
  beneficiary-year rows (232,747 distinct beneficiaries). Three tables: beneficiary,
  inpatient, outpatient.
- Built in SQL and dbt (dbt-duckdb): staging and mart models, 16 check models, and
  16 singular tests with severity (error/warn). All SQL is in `.sql` files.
- All the named checks exist: broken links, duplicate keys (inpatient and
  outpatient), impossible dates, payment logic (inpatient and outpatient payment
  identity), and coverage logic (claims after death, claims with no coverage).
- Say "about 1.7 million claims" if rounding.

## (b) The detection test

> Measured the checks against errors planted on purpose, catching 100% of planted
> defects at 100% precision.

**PARTLY TRUE. The catch rate is real but precision must state its grain.**

- Catch rate (recall): **100.00%** with the content-based `logical_duplicates`
  check in place, **83.33%** with the exact-key checks alone. The exact-key
  duplicate checks are blind to a claim resubmitted under a new id, which is the
  one planted defect type they miss.
- Precision: **100% at the pair level** (no flag lands outside a planted pair) and
  **85.71% at the strict claim level**. They differ because the dedup check returns
  both members of each content pair for review, so it also flags the original each
  near-duplicate was copied from.
- What to change: do not write a bare "100% precision". Write it as "catching 100%
  of planted defects (83.33% with exact-key checks alone) at 100% pair-level
  precision, 85.71% at the strict claim level". The 100% recall depends on adding
  the content-based duplicate check, so keep that honest too.

## (c) Covered days vs length of stay

> Found that 5.32% of inpatient claims had covered days that disagreed with length
> of stay, and separated the share explained by coverage rules from the share with
> no legitimate explanation.

**PARTLY TRUE. The number and the separation are real, but most of the gap is not
explainable, which the bullet should say.**

- 5.32% is real: 7,081 of 133,139 evaluated inpatient claims disagree.
- The split was done: 19.47% of the disagreements have a rule we can test (1,365
  same-day stays plus 14 that meet the benefit-exhaustion necessary condition), and
  80.53% (5,702 claims) cannot be explained from the available fields.
- What to change: do not imply the explained share is large. The honest wording is
  "separated the ~19% with a testable coverage-rule explanation from the ~81% that
  the available fields cannot explain". Rules we could not test (benefit-period
  tracking, lifetime reserve days, leave-of-absence days, denied days) sit inside
  the unexplained share.

## (d) Scheduling and publishing

> Scheduled the checks with GitHub Actions and published a quality scorecard and a
> Plotly dashboard.

**PARTLY TRUE. Everything is built; the scheduled runs and the published page go
live after the repo is pushed and Pages is enabled.**

- GitHub Actions: `ci.yml` runs the checks on every push and on a weekly cron
  (Monday 06:00 UTC) and fails the build on error-level failures; `detection-demo.yml`
  runs the gate on the planted fixture and fails on purpose. Both are real
  workflows, but the scheduled run only starts after you push the repo.
- Important scope note: the scheduled Actions run the dbt checks on a small
  committed fixture (about 2,800 claims in `data/fixtures/clean`), not the full
  1,716,619-claim dataset. The full run is local via `make all` (the raw CMS files
  are too big to commit). So the weekly CI proves the checks still pass on a known
  clean sample; it does not re-scan 1.7M claims.
- Scorecard: `docs/scorecard.html` is built from the run history.
- Dashboard: `docs/index.html` built with **Plotly** (not Tableau; Tableau Public
  needs a manual account and upload, so a static Plotly page on GitHub Pages is the
  reproducible choice). It is published once you enable GitHub Pages.
- What to change: if you want it fully TRUE, push the repo and enable Pages, then
  the scheduled CI and the live dashboard URL are real. Use "Plotly dashboard", not
  "Tableau".

## The most important real numbers

- **1,716,619 claims** checked across three linked tables with 16 dbt checks.
- Detection test: **100% catch rate** (83.33% with exact-key checks alone),
  **100% pair-level precision / 85.71% strict claim-level precision**.
- **5.32%** of inpatient claims have covered days that disagree with length of stay;
  only **19.47%** of that is explainable from the fields, **80.53%** is not.
- One clear real defect: **5,236 claims with a negative payment**.

## Dates

- Work done: 2026-12-24 (started 2026-12-24).
