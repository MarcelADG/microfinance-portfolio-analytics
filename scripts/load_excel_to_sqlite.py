#!/usr/bin/env python3
"""
Load the cleaned microfinance Excel workbook into a local SQLite database.

The cleaned workbook remains the source of truth. This loader creates a
privacy-safe SQL staging layer with stable display IDs instead of raw
operational borrower/loan IDs.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKBOOK = ROOT / "output" / "microfinance_cleaned_eda.xlsx"
DEFAULT_DATABASE = ROOT / "data" / "microfinance_analytics.sqlite"

CLEANED_USECOLS = [
    "borrower_id",
    "loan_id",
    "loan_date",
    "loan_type",
    "loan_subtype",
    "loan_amount",
    "term_months",
    "payment_date",
    "due_date",
    "days_late",
    "installment_period",
    "principal_paid",
    "interest_paid",
    "penalty_paid",
    "admin_or_other_fee",
    "paid_with_deposit",
    "total_paid",
    "village",
    "district",
    "city_regency",
    "gender",
    "age_band",
    "occupation_category",
    "estimated_remaining_principal",
    "principal_repayment_rate",
    "paid_off_flag",
    "borrower_loan_count",
    "repeat_borrower_flag",
    "loan_month_year",
    "payment_month_year",
    "late_payment_flag",
    "has_penalty_flag",
    "needs_occupation_review",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load cleaned workbook sheets into SQLite.")
    parser.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK, help="Path to output/microfinance_cleaned_eda.xlsx.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE, help="Path to SQLite database to create.")
    return parser.parse_args()


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def display_gender(value: Any) -> str:
    if is_missing(value):
        return "Unknown / Missing"
    text = str(value).strip().upper()
    if text in {"", "NAN", "NONE", "NULL", "UNKNOWN"}:
        return "Unknown / Missing"
    if text in {"L", "LAKI-LAKI", "LELAKI", "PRIA", "MALE"}:
        return "Male"
    if text in {"P", "PEREMPUAN", "WANITA", "FEMALE"}:
        return "Female"
    return "Other / Unknown"


def to_iso_date(series: pd.Series) -> pd.Series:
    dates = pd.to_datetime(series, errors="coerce")
    return dates.dt.strftime("%Y-%m-%d").where(dates.notna(), None)


def normalize_text(series: pd.Series, default: str = "Unknown") -> pd.Series:
    return series.astype("string").fillna(default).replace({"": default})


def normalize_month_key(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip()
    return text.where(text.notna() & (text != ""), None)


def normalize_bool(series: pd.Series) -> pd.Series:
    return series.fillna(False).astype(bool).astype(int)


def make_display_id_map(values: pd.Series, prefix: str) -> dict[str, str]:
    unique_values = sorted(str(value) for value in values.dropna().unique())
    return {value: f"{prefix}_{idx:06d}" for idx, value in enumerate(unique_values, start=1)}


def build_staging_installments(workbook: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    columns = pd.read_excel(workbook, sheet_name="Cleaned_Data", nrows=0).columns.tolist()
    missing = sorted(set(CLEANED_USECOLS) - set(columns))
    if missing:
        raise ValueError(f"Cleaned_Data is missing required column(s): {', '.join(missing)}")

    cleaned = pd.read_excel(workbook, sheet_name="Cleaned_Data", usecols=CLEANED_USECOLS)
    loan_id_map = make_display_id_map(cleaned["loan_id"], "Loan")
    borrower_id_map = make_display_id_map(cleaned["borrower_id"], "Borrower")

    safe = cleaned.copy()
    safe.insert(0, "installment_row_number", np.arange(1, len(safe) + 1))
    safe["loan_display_id"] = safe["loan_id"].map(lambda value: loan_id_map.get(str(value)) if not is_missing(value) else None)
    safe["borrower_display_id"] = safe["borrower_id"].map(lambda value: borrower_id_map.get(str(value)) if not is_missing(value) else None)

    for col in ["loan_date", "payment_date", "due_date"]:
        safe[col] = to_iso_date(safe[col])

    for col in ["loan_month_year", "payment_month_year"]:
        safe[col] = normalize_month_key(safe[col])

    for col in ["loan_type", "loan_subtype", "village", "district", "city_regency", "age_band", "occupation_category"]:
        safe[col] = normalize_text(safe[col])

    safe["gender"] = safe["gender"].map(display_gender)

    for col in ["paid_off_flag", "repeat_borrower_flag", "late_payment_flag", "has_penalty_flag", "needs_occupation_review"]:
        safe[col] = normalize_bool(safe[col])

    numeric_cols = [
        "loan_amount",
        "term_months",
        "days_late",
        "installment_period",
        "principal_paid",
        "interest_paid",
        "penalty_paid",
        "admin_or_other_fee",
        "paid_with_deposit",
        "total_paid",
        "estimated_remaining_principal",
        "principal_repayment_rate",
        "borrower_loan_count",
    ]
    for col in numeric_cols:
        safe[col] = pd.to_numeric(safe[col], errors="coerce")

    safe = safe.drop(columns=["borrower_id", "loan_id"])

    id_reference = pd.concat(
        [
            pd.DataFrame({"raw_id_type": "loan", "display_id": list(loan_id_map.values())}),
            pd.DataFrame({"raw_id_type": "borrower", "display_id": list(borrower_id_map.values())}),
        ],
        ignore_index=True,
    )
    return safe, id_reference


def calculate_reference_kpis(staging: pd.DataFrame) -> pd.DataFrame:
    loan = (
        staging.groupby("loan_display_id", dropna=False)
        .agg(
            borrower_display_id=("borrower_display_id", "first"),
            loan_amount=("loan_amount", "max"),
            principal_repaid=("principal_paid", "sum"),
            total_collected=("total_paid", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "max"),
            paid_off_flag=("paid_off_flag", "max"),
            has_late_payment=("late_payment_flag", "max"),
            has_penalty=("has_penalty_flag", "max"),
        )
        .reset_index()
    )
    total_disbursed = float(loan["loan_amount"].sum())
    principal_repaid = float(loan["principal_repaid"].sum())
    estimated_remaining = float(loan["estimated_remaining_principal"].sum())
    row = {
        "source": "python_loader_reference_from_cleaned_workbook",
        "total_disbursed": total_disbursed,
        "principal_repaid": principal_repaid,
        "total_collected": float(loan["total_collected"].sum()),
        "estimated_remaining_principal": estimated_remaining,
        "loan_count": int(loan["loan_display_id"].nunique()),
        "borrower_count": int(loan["borrower_display_id"].nunique()),
        "active_loans": int((loan["estimated_remaining_principal"] > 0).sum()),
        "principal_repayment_rate": principal_repaid / total_disbursed if total_disbursed else None,
        "late_loan_rate": float(loan["has_late_payment"].mean()),
        "penalty_loan_rate": float(loan["has_penalty"].mean()),
        "average_loan_size": float(loan["loan_amount"].mean()),
    }
    return pd.DataFrame([row])


def load_optional_sheet(workbook: Path, sheet_name: str) -> pd.DataFrame:
    try:
        return pd.read_excel(workbook, sheet_name=sheet_name)
    except ValueError:
        return pd.DataFrame()


def assert_safe_columns(df: pd.DataFrame, table_name: str) -> None:
    forbidden = {"borrower_id", "loan_id", "borrower_name", "member_name", "phone_number", "member_address", "date_of_birth"}
    found = forbidden.intersection(set(df.columns))
    if found:
        raise ValueError(f"{table_name} contains forbidden public column(s): {', '.join(sorted(found))}")


def main() -> None:
    args = parse_args()
    workbook = args.workbook.resolve()
    database = args.database.resolve()
    if not workbook.exists():
        raise FileNotFoundError(f"Workbook not found: {workbook}")

    database.parent.mkdir(parents=True, exist_ok=True)
    if database.exists():
        database.unlink()

    staging, id_reference = build_staging_installments(workbook)
    reference_kpis = calculate_reference_kpis(staging)
    occupation_standardization = load_optional_sheet(workbook, "Occupation_Standardization")

    # Occupation standardization contains raw occupation text, not borrower PII.
    for table_name, df in {
        "stg_installments": staging,
        "stg_display_id_reference": id_reference,
        "stg_workbook_reference_kpis": reference_kpis,
        "stg_occupation_standardization": occupation_standardization,
    }.items():
        assert_safe_columns(df, table_name)

    with sqlite3.connect(database) as conn:
        staging.to_sql("stg_installments", conn, if_exists="replace", index=False)
        id_reference.to_sql("stg_display_id_reference", conn, if_exists="replace", index=False)
        reference_kpis.to_sql("stg_workbook_reference_kpis", conn, if_exists="replace", index=False)
        if not occupation_standardization.empty:
            occupation_standardization.to_sql("stg_occupation_standardization", conn, if_exists="replace", index=False)
        metadata = pd.DataFrame(
            [
                {"key": "source_workbook", "value": str(workbook.relative_to(ROOT)) if workbook.is_relative_to(ROOT) else str(workbook)},
                {"key": "loaded_at", "value": datetime.now().isoformat(timespec="seconds")},
                {"key": "installment_rows", "value": str(len(staging))},
                {"key": "loan_display_ids", "value": str(staging["loan_display_id"].nunique())},
                {"key": "borrower_display_ids", "value": str(staging["borrower_display_id"].nunique())},
                {"key": "privacy_note", "value": "Raw operational borrower/loan IDs and direct PII are excluded from SQLite staging tables."},
            ]
        )
        metadata.to_sql("stg_load_metadata", conn, if_exists="replace", index=False)

    print(f"SQLite database created: {database}")
    print("\nLoaded tables:")
    print(f"- stg_installments: {len(staging):,} rows")
    print(f"- stg_display_id_reference: {len(id_reference):,} display IDs")
    print(f"- stg_workbook_reference_kpis: {len(reference_kpis):,} row")
    if not occupation_standardization.empty:
        print(f"- stg_occupation_standardization: {len(occupation_standardization):,} rows")

    print("\nCalculated private workbook reference metrics:")
    row = reference_kpis.iloc[0].to_dict()
    for key in ["total_disbursed", "principal_repaid", "estimated_remaining_principal", "loan_count", "borrower_count", "active_loans"]:
        print(f"- {key}: {row[key]}")
    print("\nPrivacy check: no PII columns or raw operational borrower/loan ID columns loaded.")


if __name__ == "__main__":
    main()
