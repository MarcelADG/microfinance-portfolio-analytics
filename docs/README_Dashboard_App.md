# Synthetic dashboard guide

All public records are generated fictional data. No real company or customer data is included, including aggregate totals. The sample is not anonymized company data.

Run `python scripts/generate_synthetic_demo.py`, then `npm ci` and `npm run dev` from `dashboard/`. Run `npm run build` for the static application. The generator requires numpy and pandas from the root requirements file.

The dashboard includes: executive overview, repayment trends, loan type, collection priorities, borrower segments, fictional geography, occupation data quality, and source integration with fixed-cohort loan-age comparisons. Trend and collection filters operate on synthetic records; static KPI cards and aggregate segment pages show the complete synthetic baseline.

The sample contains 480 loans and 320 fictional borrowers, generated independently with seed 94731. IDs start with `SyntheticLoan_` or `SyntheticBorrower_`; places start with `Demo`. Product labels are illustrative. All displayed ratios describe this invented sample.

`dashboard/public/data/` contains eleven application payloads and a synthetic provenance manifest. The persistent app notice and payload labels identify the data class. The private workbook exporter writes to `output/dashboard_data_private/` and refuses to write under `dashboard/public/`.

Collection flags are demonstration heuristics, not default probabilities or a validated credit score. Observed receipt delays are not current delinquency. Profiles and demographic charts are fictional UI examples.

## Synthetic source integration view

This view reconciles two deliberately scoped extracts from the invented simulation. It ignores exact repeated keys, quarantines an injected changed loan assignment and admits new keys. A source coverage table separates the earlier positive-derived-balance population from the subset present in the incoming slice. The fixed 90-day-eligible observed cohort supplies all three receipt horizons, so denominators remain stable.

The dates and controlled revision are teaching fixtures. Earlier versions and both candidate aliases stay visible in the review queue; affected aliases are excluded from cohort calculations. Calendar age is not source completeness. The page's thirteen controls and a separate SQL fixture test are reproducible without private sources. Global dashboard filters do not alter this declared scenario.
