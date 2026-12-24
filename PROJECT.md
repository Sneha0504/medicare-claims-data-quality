# Medicare Claims Data Quality Framework

Repo: `medicare-claims-data-quality`

## Goal

Build an automated, reusable data quality framework for linked Medicare claims
files, prove how well it catches problems by testing it against errors planted on
purpose, and separate real defects from normal Medicare structure.

Everything reported must come from real runs. Never invent a number, never claim
a feature that was not actually built, and if a result differs from what a resume
bullet expects, report the real result.

## Data (public, free, no login)

CMS DE-SynPUF (synthetic Medicare claims): Beneficiary Summary files, Inpatient
Claims, Outpatient Claims. Use enough samples to reach roughly 800,000+ claims.

- Put files in `data/raw/`. State clearly in the README that the data is
  synthetic and what that means for the findings.

### Verified data access (resolved during setup, 2026-12-24)

Each sample has its own download page; scrape the page for the actual zip hrefs
(CMS naming is inconsistent) rather than guessing file names. Sample 1 page:
`https://www.cms.gov/research-statistics-data-and-systems/downloadable-public-use-files/synpufs/desample01`
(DESample02, DESample03, ... for other samples).

Confirmed working Sample 1 links (relative hrefs resolve against `https://www.cms.gov`):
- 2008 beneficiary: `/research-statistics-data-and-systems/downloadable-public-use-files/synpufs/downloads/de1_0_2008_beneficiary_summary_file_sample_1.zip`
- 2009 beneficiary: `.../downloads/de1_0_2009_beneficiary_summary_file_sample_1.zip`
- 2010 beneficiary (QUIRK): `/research-statistics-data-and-systems/statistics-trends-and-reports/synpufs/downloads/de1_0_2010_beneficiary_summary_file_sample_20.zip` (the `sample_20` slug serves `DE1_0_2010_Beneficiary_Summary_File_Sample_1.zip` per content-disposition)
- Inpatient: `.../downloads/de1_0_2008_to_2010_inpatient_claims_sample_1.zip` (~4 MB)
- Outpatient: `.../downloads/de1_0_2008_to_2010_outpatient_claims_sample_1.zip` (~34 MB, the bulk of the claim count)

Plan: use Samples 1 and 2 to comfortably exceed 800k claims and give material for
the duplicate-claim-ID structural analysis. Report the REAL total claim count.
Codebook: CMS "DE-SynPUF Codebook" (de-10-codebook.pdf). If the network is
blocked, tell the user exactly which files to download and where to place them,
then continue.

## Build

1. Load into DuckDB. All SQL in `.sql` files. Build the pipeline in dbt with
   staging and mart layers (dbt-duckdb).
2. Core integrity checks, each with a count and rate: broken links (claims whose
   beneficiary is missing), duplicate keys, impossible dates (end before start,
   admission after discharge, dates outside the coverage year), out-of-range
   values (negative payments, implausible stays, missing required fields).
3. Claim logic checks (rules payer data teams use): payment components that do
   not add up to the total paid, claims after a beneficiary's death date, claims
   in months with no coverage, overlapping inpatient stays for the same patient,
   outpatient claims inside an inpatient stay where that is unexpected.
4. Inpatient consistency: compare covered days to length of stay, count
   disagreements, and separate the share explained by legitimate Medicare rules
   (testable from the available fields only, say which rules you could and could
   not test) from the share with no legitimate explanation.
5. Duplicate claim IDs: investigate whether they look like entry errors or a
   structural pattern (for example one header row with several line rows). Show
   the evidence.
6. Classify every finding as real defect, expected Medicare structure, or
   unresolved, with reasoning.
7. Detection test (the key upgrade): copy a clean subset, plant known errors at
   fixed rates (duplicates 1%, bad dates 0.5%, orphan claims 0.5%, payment
   mismatches 0.5%), run the checks, and report precision and recall per check
   against the planted ground truth. Report honestly where checks miss things.
8. Framework: express checks as dbt tests with severity levels (error, warn),
   store every run in a run-history table, and generate a one-page quality
   scorecard (HTML) with pass rates by check and trend across runs.
9. Automation: GitHub Actions workflow that reruns checks on every push and on a
   weekly schedule, and fails the build on error-level failures. Show one real
   passing run and one real failing run (using the planted-error data).
10. Dashboard: Tableau Public if possible, otherwise Plotly published as HTML on
    GitHub Pages. Conventional charts (axes, gridlines, labels, standard
    palettes). Say exactly which tool was used.
11. Findings memo (`docs/findings.md`): method, results, assumptions,
    limitations. README with how to rerun, pinned requirements, one command to
    run everything, unit tests for key checks. No em dashes.

## RESUME_CLAIMS.md

After the build, test each bullet against the real results and mark TRUE, PARTLY
TRUE (say what to change), or FALSE. Replace the numbers with the real ones:

(a) "Built an automated data quality framework in SQL and dbt for a linked
three-table Medicare claims dataset of about [actual] claims, checking broken
links, duplicate keys, impossible dates, and payment and coverage logic."
(b) "Measured the checks against errors planted on purpose, catching [actual]% of
planted defects at [actual]% precision."
(c) "Found that [actual]% of inpatient claims had covered days that disagreed
with length of stay, and separated the share explained by coverage rules from the
share with no legitimate explanation."
(d) "Scheduled the checks with GitHub Actions and published a quality scorecard
and a [tool actually used] dashboard."

Also list the two or three most important real numbers and the dates the work was
done.

## Code style (standing constraints)

- Write simple, readable code that works, the way a student would. Do not
  over-engineer.
- No em dashes anywhere in code, comments, or prose.
- All work is authored by Sneha Mishra. No third-party authorship attribution in
  commits, PRs, code, or docs.
- Real runs only. No fabricated numbers. No claimed-but-unbuilt features.
