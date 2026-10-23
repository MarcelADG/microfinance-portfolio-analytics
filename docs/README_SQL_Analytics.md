# SQL analytics workflow

The public repository contains reusable SQL and Python transformation patterns. Public dashboard examples are synthetic. Company-derived SQLite databases and CSV outputs remain private even when direct identifiers have been removed.

For authorized local processing, `scripts/load_excel_to_sqlite.py` loads the cleaned workbook into a local SQLite database. `scripts/run_sql_analytics.py` executes the available SQL modules and exports results under the private output directory. The SQL workflow requires its complete SQL source files; this publication cleanup does not restore or alter unrelated local file deletions.

Metrics count original principal once per loan, aggregate recorded principal/interest/cash separately and calculate descriptive borrower/product summaries. SQL validation compares each run with `stg_workbook_reference_kpis`, calculated from that run's workbook. No company benchmark totals are hardcoded in the public source.

A validated arithmetic identity does not establish an official account balance, a complete contractual schedule, default probability or operational impact. Publish code and synthetic examples only. Databases, CSVs, raw inputs and reports from real sources belong in private local storage.
