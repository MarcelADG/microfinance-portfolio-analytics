#!/usr/bin/env python3
"""
Run the SQLite analytics layer and export portfolio-ready SQL outputs.

This script executes the SQL files in order, exports final tables to CSV, and
validates the SQL KPI totals against the cleaned-workbook reference totals.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = ROOT / "data" / "microfinance_analytics.sqlite"
DEFAULT_SQL_DIR = ROOT / "sql"
DEFAULT_OUTPUT_DIR = ROOT / "output" / "sql_exports"

SQL_FILES = [
    "00_schema.sql",
    "01_portfolio_kpis.sql",
    "02_borrower_segments.sql",
    "03_collection_priorities.sql",
    "04_repayment_trends.sql",
    "05_loan_type_performance.sql",
    "06_geography_occupation_segments.sql",
]

EXPORT_TABLES = [
    "portfolio_kpis",
    "borrower_loan_sequences",
    "borrower_segments",
    "collection_priorities",
    "collection_priority_summary",
    "collection_priority_framework",
    "repayment_trends",
    "loan_type_performance",
    "district_performance",
    "village_performance",
    "city_regency_performance",
    "geography_performance",
    "occupation_performance",
]

# Compare with this run's workbook-derived reference; no company totals
# are embedded in public source code.
VALIDATED_METRICS = ["total_disbursed", "principal_repaid", "estimated_remaining_principal", "loan_count", "borrower_count", "active_loans", "principal_repayment_rate"]


FORBIDDEN_PUBLIC_COLUMNS = {
    "borrower_id",
    "loan_id",
    "raw_borrower_id",
    "raw_loan_id",
    "member_name",
    "borrower_name",
    "phone_number",
    "full_address",
    "member_address",
    "date_of_birth",
    "dob",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run SQL analytics and export CSV outputs.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE, help="Path to data/microfinance_analytics.sqlite.")
    parser.add_argument("--sql-dir", type=Path, default=DEFAULT_SQL_DIR, help="Directory containing SQL files.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Directory for exported SQL CSV files.")
    return parser.parse_args()


def read_sql_files(sql_dir: Path) -> dict[str, str]:
    sql_text_by_file: dict[str, str] = {}
    missing = []
    for filename in SQL_FILES:
        path = sql_dir / filename
        if not path.exists():
            missing.append(str(path))
            continue
        sql_text_by_file[filename] = path.read_text(encoding="utf-8")
    if missing:
        raise FileNotFoundError("Missing SQL file(s): " + ", ".join(missing))
    return sql_text_by_file


def validate_sql_constructs(sql_text_by_file: dict[str, str]) -> None:
    all_sql = "\n".join(sql_text_by_file.values()).upper()
    checks = {
        "CTE_WITH": r"\bWITH\b",
        "WINDOW_OVER": r"\bOVER\s*\(",
        "ROW_NUMBER": r"\bROW_NUMBER\s*\(",
        "COUNT_OVER": r"\bCOUNT\s*\([^)]*\)\s*OVER\s*\(",
        "NTILE": r"\bNTILE\s*\(",
        "RANK": r"\bRANK\s*\(",
    }
    found = {name: bool(re.search(pattern, all_sql)) for name, pattern in checks.items()}
    missing = [name for name, present in found.items() if not present]
    if missing:
        raise ValueError("SQL construct validation failed. Missing: " + ", ".join(missing))

    print("SQL construct validation:")
    for name, present in found.items():
        print(f"  {name}: {'yes' if present else 'no'}")


def execute_sql_files(conn: sqlite3.Connection, sql_text_by_file: dict[str, str]) -> None:
    for filename in SQL_FILES:
        print(f"Running {filename}...")
        conn.executescript(sql_text_by_file[filename])
    conn.commit()


def get_table_names(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type IN ('table', 'view')
        """
    ).fetchall()
    return {row[0] for row in rows}


def assert_public_export_safe(df: pd.DataFrame, table_name: str) -> None:
    normalized_cols = {str(col).strip().lower() for col in df.columns}
    forbidden = normalized_cols.intersection(FORBIDDEN_PUBLIC_COLUMNS)
    if forbidden:
        raise ValueError(f"{table_name} contains forbidden public column(s): {', '.join(sorted(forbidden))}")

    raw_id_columns = [col for col in normalized_cols if col.startswith("raw_") or col.endswith("_raw_id")]
    if raw_id_columns:
        raise ValueError(f"{table_name} contains raw ID-like column(s): {', '.join(sorted(raw_id_columns))}")


def export_tables(conn: sqlite3.Connection, output_dir: Path) -> list[tuple[str, int, Path]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    existing = get_table_names(conn)
    exported: list[tuple[str, int, Path]] = []
    for table in EXPORT_TABLES:
        if table not in existing:
            raise ValueError(f"Expected SQL output table/view not found: {table}")
        df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
        assert_public_export_safe(df, table)
        output_path = output_dir / f"{table}.csv"
        df.to_csv(output_path, index=False)
        exported.append((table, len(df), output_path))
    return exported


def validate_kpis(conn: sqlite3.Connection) -> pd.DataFrame:
    kpis = pd.read_sql_query("SELECT * FROM portfolio_kpis", conn)
    if kpis.empty:
        raise ValueError("portfolio_kpis is empty.")
    row = kpis.iloc[0]

    reference = pd.read_sql_query("SELECT * FROM stg_workbook_reference_kpis", conn)
    if len(reference) != 1:
        raise ValueError("Exactly one workbook reference row is required.")
    print("KPI validation against this run's private workbook reference:")
    results = []
    for metric in VALIDATED_METRICS:
        expected = float(reference.iloc[0][metric])
        tolerance = 1e-9 if metric.endswith("rate") else .01 if metric not in {"loan_count", "borrower_count", "active_loans"} else 0
        actual = float(row[metric])
        difference = actual - expected
        passed = abs(difference) <= tolerance
        print(f"  {metric}: actual={actual:,.6f} expected={expected:,.6f} diff={difference:,.6f} {'OK' if passed else 'CHECK'}")
        results.append(
            {
                "metric": metric,
                "actual": actual,
                "expected": expected,
                "difference": difference,
                "tolerance": tolerance,
                "passed": passed,
            }
        )
    validation = pd.DataFrame(results)
    if not bool(validation["passed"].all()):
        failed = ", ".join(validation.loc[~validation["passed"], "metric"].tolist())
        raise AssertionError(f"SQL KPI validation failed for: {failed}")
    return validation


def main() -> None:
    args = parse_args()
    database = args.database.resolve()
    sql_dir = args.sql_dir.resolve()
    output_dir = args.output_dir.resolve()

    if not database.exists():
        raise FileNotFoundError(f"SQLite database not found: {database}. Run scripts/load_excel_to_sqlite.py first.")

    sql_text_by_file = read_sql_files(sql_dir)
    validate_sql_constructs(sql_text_by_file)

    with sqlite3.connect(database) as conn:
        execute_sql_files(conn, sql_text_by_file)
        validation = validate_kpis(conn)
        exported = export_tables(conn, output_dir)
        validation.to_csv(output_dir / "sql_kpi_validation.csv", index=False)

    print("Exported SQL analytics CSV files:")
    for table, row_count, output_path in exported:
        display_path = output_path.relative_to(ROOT) if output_path.is_relative_to(ROOT) else output_path
        print(f"  {table}: {row_count:,} rows -> {display_path}")
    print(f"  sql_kpi_validation: {len(validation):,} rows -> {output_dir / 'sql_kpi_validation.csv'}")
    print("SQL analytics completed successfully.")


if __name__ == "__main__":
    main()
