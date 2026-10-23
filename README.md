# Microfinance Portfolio Analytics — synthetic public demonstration

The public dashboard uses **entirely synthetic data**: 480 fictional loans, 320 fictional borrowers, invented dates, amounts, places and profile fields. The generator uses a fixed random seed and never opens company exports or private analysis files. The sample is not calibrated to company statistics and does not represent a bank's customers or performance.

This project demonstrates Python transformations, a React dashboard, SQL analytics patterns, repayment aggregation, borrower segmentation and transparent collection-review rules. Private company-based analysis is retained locally, outside the public repository. Its findings and files are not part of this demonstration.

## Run the public demo

```bash
pip install -r requirements.txt
python scripts/generate_synthetic_demo.py
cd dashboard
npm ci
npm run dev
```

The generated JSON is already included in `dashboard/public/data/`. Regeneration is deterministic. Every payload is labeled synthetic, and the app shows a persistent synthetic-data notice. `synthetic_manifest.json` records the seed, generator hash, file hashes and arithmetic checks.

## Public features

- Executive KPIs and monthly disbursement/receipt charts.
- Product, borrower, fictional geography and occupation summaries.
- Searchable fictional loan records with explainable collection-priority rules.
- A data quality and assumptions page that explains the sample.

Loan amount is counted once per generated loan. Estimated remaining principal is fictional original principal less generated principal receipts. Historical lateness flags are activity measures. They do not establish current arrears, default probability or a validated risk score. Demographic charts illustrate UI behavior and are not underwriting recommendations.

## Source integration and consistent loan-age comparisons

The **Source Integration & Cohorts** dashboard view adds a reproducible SQL analysis of two independently invented extracts. In this synthetic scenario, 451 incoming activities contain 14 exact repeats, one deliberately injected loan-assignment revision and 436 new keys. Key-controlled ingestion avoids duplicating Rp 2,291,667 of fictional principal. The review queue retains both candidate loan assignments for adjudication.

The incoming extract selects recent fictional originations. Coverage reporting shows why this slice cannot update a complete older-book balance. A common sample of 110 calendar-eligible, unaffected observed loan IDs supports principal-receipt comparisons at days 30, 60 and 90 without changing product denominators. All results are synthetic illustrations, not findings about an institution or evidence of credit improvement.

The shared generator executes [the source integration module](scripts/synthetic_member_history.py) and [SQL analysis](sql/07_source_integration_demo.sql), then publishes the synthetic JSON to the existing dashboard. Thirteen method checks verify source partitions, the controlled revision, financial reconciliation, idempotence, conflict exclusion, fixed denominators and inclusive calendar boundaries. Reproduce with:

```bash
python scripts/generate_synthetic_demo.py
python scripts/test_synthetic_integration.py
```

## Private local workflow

The retained Excel/SQLite/SQL tools can process authorized inputs locally. Their outputs, source workbooks, private analyses, company findings and historical presentation assets are excluded from publication. The company-derived JSON exporter defaults to `output/dashboard_data_private/` and refuses the public asset directory. Running the private workflow never refreshes the public sample.

Original company-derived screenshots and PDF have been preserved in private local storage and removed from the public artifact set. The current working tree remediation does not erase earlier Git history or remote copies.

## Documentation

- [Dashboard guide](docs/README_Dashboard_App.md)
- [Synthetic validation](docs/DASHBOARD_REVIEW.md)
- [Private Excel workflow boundary](docs/README_Excel_Pipeline.md)
- [SQL workflow](docs/README_SQL_Analytics.md)
- [Publication rules](docs/PUBLIC_RELEASE_CHECKLIST.md)
