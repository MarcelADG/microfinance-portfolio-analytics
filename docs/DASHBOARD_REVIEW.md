# Public synthetic demonstration validation

The public asset set was replaced with a new fixed-seed simulation. No company workbook, private database, original JSON, original screenshot or original aggregate was used to construct the sample.

The generator validates loan/member counts, principal arithmetic, monthly/product reconciliation, the collection population, fictional display identifiers and fictional place labels. `dashboard/public/data/synthetic_manifest.json` records these checks and hashes. Running the generator twice produces identical application payloads.

Public-safe source code reuses generic transformations. Historical company benchmark constants were removed from the loader and SQL runner; the SQL runner now compares each run with that run's workbook-derived reference table.

Company-derived screenshots and the old Power BI PDF are preserved privately and excluded from the public working tree. Public documentation presents the synthetic demonstration without real company numerical findings. Private analyses remain local.

These checks address the current working tree. They do not establish that old Git commits, GitHub history, prior downloads or external copies have been removed.

## Source integration methods demonstration

The shared synthetic generator now executes `sql/07_source_integration_demo.sql` through `scripts/synthetic_member_history.py`. Eleven synthetic payloads plus the manifest support nine app views. The source scenario uses invented extract dates and an intentionally injected changed key. It reads no private file or company statistic.

Thirteen scenario controls cover exact/new/revised key partitions, retention of earlier versions, financial reconciliation, idempotent repeated ingestion, conflict-alias exclusion, calendar maturity, common product denominators and inclusive day boundaries. A separate `scripts/test_synthetic_integration.py` fixture checks revision handling and financial deduplication against explicit expected results.
