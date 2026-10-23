#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f "input/historis.xlsx" || ! -f "input/data anggota jatiwangi.xlsx" ]]; then
  cat <<'MISSING_INPUTS'
Private raw Excel files are not included in the public repository.

To rebuild the full pipeline, place these files in input/:
- historis.xlsx
- data anggota jatiwangi.xlsx

To view the dashboard without raw files, run:
cd dashboard
npm install
npm run dev
MISSING_INPUTS
  exit 1
fi

echo "1/4 Rebuilding cleaned Excel analytics workbook..."
python scripts/build_microfinance_excel_pipeline.py

echo "2/4 Exporting private local dashboard JSON (public synthetic sample unchanged)..."
python scripts/export_dashboard_data.py

echo "3/4 Loading cleaned workbook into SQLite..."
python scripts/load_excel_to_sqlite.py

echo "4/4 Running SQL analytics exports..."
python scripts/run_sql_analytics.py

cat <<'NEXT_STEPS'

Private pipeline complete. Its workbook/database/CSV/JSON outputs stay private.
The public dashboard continues to use independently generated synthetic data.

To run the React dashboard:
cd dashboard
npm install
npm run dev
NEXT_STEPS
