# Excel pipeline — private local use

The public dashboard is generated directly in memory by `scripts/generate_synthetic_demo.py`; it does not require company workbooks. The retained Excel pipeline supports local processing of separately authorized private inputs.

Use explicit paths when running the private cleaner:

```bash
python scripts/build_microfinance_excel_pipeline.py --history-file /private/path/history.xlsx --member-file /private/path/members.xlsx --output-file output/microfinance_cleaned_eda.xlsx
```

The pipeline parses repeated export headers, normalizes supported fields, groups activities into loan records and calculates descriptive summaries. Inputs and generated workbooks remain private. Missing schedules and official balance/status definitions limit credit-risk interpretation.

`python scripts/export_dashboard_data.py` produces local JSON under `output/dashboard_data_private/`. The exporter refuses public asset destinations. Pseudonymous identifiers and aggregate company outputs are still company data and must not be published.

Never copy private workbooks, local JSON, data-quality evidence or charts into the public demo. Regenerate public examples only with the synthetic generator.
