#!/usr/bin/env python3
"""
Export private local dashboard JSON from output/microfinance_cleaned_eda.xlsx.

The dashboard uses the cleaned/EDA workbook as its source of truth. This script
does not read the raw operational exports directly.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKBOOK = ROOT / "output" / "microfinance_cleaned_eda.xlsx"
DEFAULT_OUTPUT_DIR = ROOT / "output" / "dashboard_data_private"
ESTIMATED_REMAINING_PRINCIPAL_DEFINITION = (
    "Estimated Remaining Principal is calculated as original loan amount minus cumulative principal paid to date, "
    "based on the latest available exported payment history. It is labeled estimated because it is derived from "
    "transaction history rather than pulled from an official balance column."
)
LATEST_MONTH_PARTIAL_NOTE = "Latest month may be partial due to the export cutoff date."
PRIVACY_NOTE = (
    "Borrower names, direct contact details, full location details, exact birth dates, and raw operational "
    "borrower/loan identifiers are excluded or anonymized in the dashboard export."
)

REQUIRED_SHEETS = {
    "README",
    "Cleaned_Data",
    "Data_Dictionary",
    "Data_Quality_Report",
    "Member_Data_Quality",
    "KPI_Definitions",
    "Occupation_Standardization",
    "EDA_Monthly_Trends",
    "EDA_Loan_Type_Performance",
    "EDA_Occupation_Analysis",
    "EDA_Member_Demographics",
    "EDA_Geographic_Analysis",
    "EDA_Member_Profile_Segments",
    "EDA_Borrowers",
    "EDA_Loan_Distribution",
    "EDA_Repayment_or_Installments",
    "Loan_Balance_Validation",
    "Assumptions_and_Limitations",
    "Automation_Log",
}

SENSITIVE_FIELD_FRAGMENTS = {
    "borrower_name",
    "member_name",
    "nama",
    "phone",
    "tlp",
    "hp",
    "address",
    "alamat",
    "date_of_birth",
    "tanggal_lahir",
    "tgllahir",
}
RAW_ID_KEY_NAMES = {"borrower_id", "loan_id"}

PUBLIC_TEXT_REPLACEMENTS = {
    "borrower_ids": "borrower identifiers",
    "borrower_id": "borrower identifier",
    "loan_ids": "loan identifiers",
    "loan_id": "loan identifier",
    "member_ids": "member identifiers",
    "borrower_name_removed": "name_field_removed",
    "borrower_name": "borrower name",
    "member_name": "member name",
    "member IDs": "member identifiers",
    "Member IDs": "Member identifiers",
    "Borrower IDs": "Borrower identifiers",
    "borrower IDs": "borrower identifiers",
    "Phone numbers": "Direct contact details",
    "phone numbers": "direct contact details",
    "phone": "contact detail",
    "Full addresses": "Full location details",
    "full addresses": "full location details",
    "full street address": "full location detail",
    "address": "location detail",
    "exact dates of birth": "exact birth dates",
    "date of birth": "birth date",
}

PUBLIC_COLUMN_LABELS = {
    "borrower_id": "Borrower identifier (internal, excluded)",
    "loan_id": "Loan identifier (internal, excluded)",
    "borrower_name": "Borrower name (excluded)",
    "member_name": "Member name (excluded)",
    "phone_number": "Contact detail (excluded)",
    "member_address": "Location detail (excluded)",
    "date_of_birth": "Birth date (excluded)",
}

CLEANED_USECOLS = [
    "borrower_id",
    "loan_id",
    "loan_date",
    "loan_type",
    "loan_amount",
    "payment_date",
    "due_date",
    "days_late",
    "installment_id",
    "principal_paid",
    "interest_paid",
    "penalty_paid",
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


class ExportError(RuntimeError):
    """Raised for clear data contract failures."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export dashboard-ready JSON from the cleaned EDA workbook.")
    parser.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK, help="Path to microfinance_cleaned_eda.xlsx.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Directory for generated JSON files.")
    return parser.parse_args()


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def clean_scalar(value: Any) -> Any:
    if is_missing(value):
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.date().isoformat()
    if isinstance(value, np.datetime64):
        return pd.Timestamp(value).date().isoformat()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
        return None if math.isnan(value) or math.isinf(value) else value
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def sanitize_public_text(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    text = value
    for old, new in PUBLIC_TEXT_REPLACEMENTS.items():
        text = text.replace(old, new)
    return text


def sanitize_public_frame(df: pd.DataFrame) -> pd.DataFrame:
    safe = df.copy()
    for col in safe.columns:
        if pd.api.types.is_object_dtype(safe[col]) or pd.api.types.is_string_dtype(safe[col]):
            safe[col] = safe[col].map(sanitize_public_text)
    if "column_name" in safe.columns:
        safe["column_name"] = safe["column_name"].map(lambda value: PUBLIC_COLUMN_LABELS.get(value, value))
    return safe


def mask_numeric_review_value(value: Any) -> Any:
    if is_missing(value):
        return None
    text = str(value).strip()
    if re.fullmatch(r"\d+", text):
        return "Numeric-only value hidden"
    return value


def records(df: pd.DataFrame) -> list[dict[str, Any]]:
    safe = df.replace({np.nan: None})
    return [{str(k): clean_scalar(v) for k, v in row.items()} for row in safe.to_dict(orient="records")]


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def normalize_bool(series: pd.Series) -> pd.Series:
    return series.fillna(False).astype(bool)


def normalize_dimension(series: pd.Series) -> pd.Series:
    return series.astype("string").fillna("Unknown").replace({"": "Unknown"})


def validate_workbook(workbook: Path) -> pd.ExcelFile:
    if not workbook.exists():
        raise ExportError(f"Workbook not found: {workbook}")
    xl = pd.ExcelFile(workbook)
    missing_sheets = sorted(REQUIRED_SHEETS - set(xl.sheet_names))
    if missing_sheets:
        raise ExportError(f"Missing required sheets: {', '.join(missing_sheets)}")
    cleaned_columns = pd.read_excel(workbook, sheet_name="Cleaned_Data", nrows=0).columns.tolist()
    missing_cleaned = sorted(set(CLEANED_USECOLS) - set(cleaned_columns))
    if missing_cleaned:
        raise ExportError(f"Cleaned_Data is missing required columns: {', '.join(missing_cleaned)}")
    return xl


def read_sheet(workbook: Path, sheet_name: str, **kwargs: Any) -> pd.DataFrame:
    return pd.read_excel(workbook, sheet_name=sheet_name, **kwargs)


def build_loan_level(cleaned: pd.DataFrame) -> pd.DataFrame:
    for col in ["late_payment_flag", "has_penalty_flag", "paid_off_flag", "repeat_borrower_flag", "needs_occupation_review"]:
        cleaned[col] = normalize_bool(cleaned[col])

    for col in ["loan_amount", "principal_paid", "interest_paid", "penalty_paid", "total_paid", "estimated_remaining_principal", "days_late"]:
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce").fillna(0)

    cleaned["gender"] = cleaned["gender"].map(display_gender)

    for col in ["loan_type", "district", "village", "city_regency", "age_band", "occupation_category"]:
        cleaned[col] = normalize_dimension(cleaned[col])

    loan = (
        cleaned.groupby("loan_id", dropna=False)
        .agg(
            borrower_id=("borrower_id", "first"),
            loan_date=("loan_date", "first"),
            loan_month_year=("loan_month_year", "first"),
            loan_type=("loan_type", "first"),
            loan_amount=("loan_amount", "first"),
            district=("district", "first"),
            village=("village", "first"),
            city_regency=("city_regency", "first"),
            gender=("gender", "first"),
            age_band=("age_band", "first"),
            occupation_category=("occupation_category", "first"),
            principal_repaid=("principal_paid", "sum"),
            interest_paid=("interest_paid", "sum"),
            penalty_paid=("penalty_paid", "sum"),
            total_collected=("total_paid", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "first"),
            principal_repayment_rate=("principal_repayment_rate", "first"),
            paid_off_flag=("paid_off_flag", "first"),
            late_installment_count=("late_payment_flag", "sum"),
            has_late_payment=("late_payment_flag", "max"),
            has_penalty=("has_penalty_flag", "max"),
            max_days_late=("days_late", "max"),
            average_days_late=("days_late", lambda s: s[s > 0].mean()),
            installment_rows=("installment_id", "count"),
            latest_payment_date=("payment_date", "max"),
            latest_due_date=("due_date", "max"),
            borrower_loan_count=("borrower_loan_count", "first"),
            repeat_borrower_flag=("repeat_borrower_flag", "first"),
            needs_occupation_review=("needs_occupation_review", "max"),
        )
        .reset_index()
    )
    calculated_rate = pd.Series(
        np.where(loan["loan_amount"] > 0, loan["principal_repaid"] / loan["loan_amount"], 0),
        index=loan.index,
    )
    loan["principal_repayment_rate"] = pd.to_numeric(loan["principal_repayment_rate"], errors="coerce").fillna(calculated_rate)
    loan["average_days_late"] = loan["average_days_late"].fillna(0)
    loan["status"] = np.where(loan["paid_off_flag"], "Paid off", "Active / estimated unpaid")
    return loan


def attach_display_ids(loan: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str], dict[str, str]]:
    loan = loan.copy()
    loan_values = sorted(str(value) for value in loan["loan_id"].dropna().unique())
    borrower_values = sorted(str(value) for value in loan["borrower_id"].dropna().unique())
    loan_id_map = {value: f"Loan_{idx:06d}" for idx, value in enumerate(loan_values, start=1)}
    borrower_id_map = {value: f"Borrower_{idx:06d}" for idx, value in enumerate(borrower_values, start=1)}
    loan["loan_display_id"] = loan["loan_id"].map(lambda value: loan_id_map.get(str(value)) if not is_missing(value) else None)
    loan["borrower_display_id"] = loan["borrower_id"].map(lambda value: borrower_id_map.get(str(value)) if not is_missing(value) else None)
    return loan, loan_id_map, borrower_id_map


def add_penalty_rates(eda: pd.DataFrame, loan: pd.DataFrame) -> pd.DataFrame:
    penalty = (
        loan.groupby("loan_type")
        .agg(
            penalty_loans=("has_penalty", "sum"),
            paid_off_loans=("paid_off_flag", "sum"),
            active_loans=("paid_off_flag", lambda s: int((~s).sum())),
        )
        .reset_index()
    )
    loan_counts = loan.groupby("loan_type")["loan_id"].nunique().to_dict()
    penalty["penalty_loan_rate"] = penalty.apply(lambda r: r["penalty_loans"] / loan_counts.get(r["loan_type"], 1), axis=1)
    return eda.merge(penalty, on="loan_type", how="left")


def translate_gender_exports(demographics: pd.DataFrame, profile_segments: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    demographics = demographics.copy()
    profile_segments = profile_segments.copy()
    if {"segment_field", "segment_value"}.issubset(demographics.columns):
        gender_rows = demographics["segment_field"].eq("gender")
        demographics.loc[gender_rows, "segment_value"] = demographics.loc[gender_rows, "segment_value"].map(display_gender)
    if "gender" in profile_segments.columns:
        profile_segments["gender"] = profile_segments["gender"].map(display_gender)
    return demographics, profile_segments


def build_summary(cleaned: pd.DataFrame, loan: pd.DataFrame, loan_type_perf: pd.DataFrame, sheet_names: list[str]) -> dict[str, Any]:
    total_disbursed = float(loan["loan_amount"].sum())
    principal_repaid = float(loan["principal_repaid"].sum())
    estimated_remaining = float(loan["estimated_remaining_principal"].sum())
    total_collected = float(loan["total_collected"].sum())
    loan_count = int(loan["loan_id"].nunique())
    borrower_count = int(loan["borrower_id"].nunique())
    active_loans = int((~loan["paid_off_flag"]).sum())
    paid_off_loans = int(loan["paid_off_flag"].sum())
    repayment_rate = principal_repaid / total_disbursed if total_disbursed else None
    late_rate = float(loan["has_late_payment"].mean()) if loan_count else None
    penalty_rate = float(loan["has_penalty"].mean()) if loan_count else None

    highest_late = loan_type_perf.sort_values("late_payment_rate", ascending=False).head(1)
    highest_remaining = loan_type_perf.sort_values("estimated_remaining_principal", ascending=False).head(1)
    largest_product = loan_type_perf.sort_values("total_disbursed", ascending=False).head(1)

    insights = []
    if not largest_product.empty:
        r = largest_product.iloc[0]
        insights.append(
            {
                "title": f"{r['loan_type']} is the largest product by disbursement",
                "detail": f"{r['loan_type']} accounts for {r['total_disbursed'] / total_disbursed:.1%} of total disbursed principal.",
                "severity": "info",
            }
        )
    if not highest_remaining.empty:
        r = highest_remaining.iloc[0]
        insights.append(
            {
                "title": f"{r['loan_type']} carries the most estimated remaining principal",
                "detail": f"{r['loan_type']} contributes {r['estimated_remaining_principal'] / estimated_remaining:.1%} of estimated remaining principal.",
                "severity": "warning",
            }
        )
    if not highest_late.empty:
        r = highest_late.iloc[0]
        insights.append(
            {
                "title": f"{r['loan_type']} has the highest late-loan rate",
                "detail": f"Late-loan rate is {r['late_payment_rate']:.1%}; this is a historical late-activity measure, not a collection priority label.",
                "severity": "warning",
            }
        )
    insights.append(
        {
            "title": "Portfolio view is derived from installment-level history",
            "detail": "Loan amounts are counted once per loan to avoid double-counting repeated installment rows.",
            "severity": "methodology",
        }
    )

    latest_dates = {
        "latest_loan_date": clean_scalar(pd.to_datetime(cleaned["loan_date"], errors="coerce").max()),
        "latest_payment_date": clean_scalar(pd.to_datetime(cleaned["payment_date"], errors="coerce").max()),
        "latest_due_date": clean_scalar(pd.to_datetime(cleaned["due_date"], errors="coerce").max()),
        "earliest_loan_month": clean_scalar(cleaned["loan_month_year"].dropna().min()),
        "latest_loan_month": clean_scalar(cleaned["loan_month_year"].dropna().max()),
        "earliest_payment_month": clean_scalar(cleaned["payment_month_year"].dropna().min()),
        "latest_payment_month": clean_scalar(cleaned["payment_month_year"].dropna().max()),
    }

    filters = {
        "loan_types": sorted([v for v in loan["loan_type"].dropna().unique().tolist() if v != "Unknown"]),
        "districts": sorted([v for v in loan["district"].dropna().unique().tolist() if v != "Unknown"]),
        "occupation_categories": sorted([v for v in loan["occupation_category"].dropna().unique().tolist() if v != "Unknown"]),
        "genders": sorted([v for v in loan["gender"].dropna().unique().tolist() if v != "Unknown"]),
        "age_bands": sorted([v for v in loan["age_band"].dropna().unique().tolist() if v != "Unknown"]),
        "months": sorted(set(cleaned["loan_month_year"].dropna().astype(str)) | set(cleaned["payment_month_year"].dropna().astype(str))),
    }

    return {
        "metadata": {
            "source_workbook": "output/microfinance_cleaned_eda.xlsx",
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "source_sheets": sheet_names,
            "privacy_note": PRIVACY_NOTE,
            "latest_month_partial_note": LATEST_MONTH_PARTIAL_NOTE,
        },
        "definition_notes": {
            "estimated_remaining_principal": ESTIMATED_REMAINING_PRINCIPAL_DEFINITION,
            "loan_type": "loan_type/Dvs is product type, not branch.",
            "collection_priority": "Collection Priority is a transparent, rules-based flag for collections review. It is not a machine learning model and not a validated credit risk score.",
        },
        "kpis": {
            "total_disbursed": total_disbursed,
            "total_collected": total_collected,
            "principal_repaid": principal_repaid,
            "estimated_remaining_principal": estimated_remaining,
            "loan_count": loan_count,
            "borrower_count": borrower_count,
            "principal_repayment_rate": repayment_rate,
            "active_loans": active_loans,
            "paid_off_loans": paid_off_loans,
            "late_loan_rate": late_rate,
            "penalty_loan_rate": penalty_rate,
            "average_loan_size": float(loan["loan_amount"].mean()),
        },
        "active_vs_paid_off": [
            {"status": "Active / estimated unpaid", "loan_count": active_loans},
            {"status": "Paid off", "loan_count": paid_off_loans},
        ],
        "latest_dates": latest_dates,
        "filters": filters,
        "insights": insights,
    }


def build_monthly(cleaned: pd.DataFrame, loan: pd.DataFrame, monthly_eda: pd.DataFrame, repayment_eda: pd.DataFrame) -> dict[str, Any]:
    dims = ["loan_type", "district", "occupation_category", "gender", "age_band"]

    repayment_source = cleaned[cleaned["payment_month_year"].notna()].copy()
    repayment_source["late_days_for_average"] = np.where(repayment_source["days_late"] > 0, repayment_source["days_late"], 0)
    repayment_source["late_days_count"] = np.where(repayment_source["days_late"] > 0, 1, 0)
    repayment_segments = (
        repayment_source.groupby(["payment_month_year", *dims], dropna=False)
        .agg(
            installment_rows=("installment_id", "count"),
            active_loans_with_payments=("loan_id", "nunique"),
            principal_paid=("principal_paid", "sum"),
            interest_paid=("interest_paid", "sum"),
            penalty_paid=("penalty_paid", "sum"),
            total_paid=("total_paid", "sum"),
            late_payment_rows=("late_payment_flag", "sum"),
            days_late_weighted_sum=("late_days_for_average", "sum"),
            days_late_count=("late_days_count", "sum"),
        )
        .reset_index()
    )

    disbursement_segments = (
        loan[loan["loan_month_year"].notna()]
        .groupby(["loan_month_year", *dims], dropna=False)
        .agg(
            borrower_count=("borrower_id", "nunique"),
            loan_count=("loan_id", "nunique"),
            total_disbursed=("loan_amount", "sum"),
            principal_repaid=("principal_repaid", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "sum"),
            late_loans=("has_late_payment", "sum"),
            paid_off_loans=("paid_off_flag", "sum"),
        )
        .reset_index()
    )
    disbursement_segments["average_loan_size"] = np.where(
        disbursement_segments["loan_count"] > 0,
        disbursement_segments["total_disbursed"] / disbursement_segments["loan_count"],
        0,
    )

    return {
        "overall_loan_month": records(monthly_eda.sort_values("loan_month_year")),
        "overall_payment_month": records(repayment_eda.sort_values("payment_month_year")),
        "repayment_segments": records(repayment_segments.sort_values("payment_month_year")),
        "disbursement_segments": records(disbursement_segments.sort_values("loan_month_year")),
        "filter_support": {
            "date_range": True,
            "loan_type": True,
            "district": True,
            "occupation_category": True,
            "gender": True,
            "age_band": True,
            "note": "Segment rows are aggregated from Cleaned_Data using safe non-PII dimensions.",
        },
    }


def priority_label(row: pd.Series, high_remaining_threshold: float) -> tuple[str, str, float]:
    remaining = float(row["estimated_remaining_principal"] or 0)
    late_count = int(row["late_installment_count"] or 0)
    max_days_late = float(row["max_days_late"] or 0)
    penalty = float(row["penalty_paid"] or 0)
    repayment_rate = float(row["principal_repayment_rate"] or 0)
    paid_off = bool(row["paid_off_flag"])

    if paid_off or remaining <= 0:
        return "Low Collection Priority", "Paid off or no estimated remaining principal", 0

    score = remaining + late_count * 100_000 + max_days_late * 50_000 + penalty * 2 + (1 - min(repayment_rate, 1)) * 2_000_000
    if late_count > 0 and (remaining >= high_remaining_threshold or max_days_late >= 30 or penalty > 0):
        reasons = []
        if remaining >= high_remaining_threshold:
            reasons.append("high remaining principal")
        if late_count > 1:
            reasons.append("repeated late payments")
        elif late_count > 0:
            reasons.append("late-payment activity")
        if max_days_late >= 30:
            reasons.append("30+ max days late")
        if penalty > 0:
            reasons.append("penalty activity")
        return "High Collection Priority", " and ".join(reasons).capitalize(), score

    if remaining > 0:
        if late_count > 0:
            return "Medium Collection Priority", "Unpaid principal with moderate late-payment activity", score
        return "Medium Collection Priority", "Active loan with estimated remaining principal", score

    return "Low Collection Priority", "Low or no estimated remaining principal", score


def build_collection_priorities(loan: pd.DataFrame) -> dict[str, Any]:
    active = loan[loan["estimated_remaining_principal"] > 0]
    high_threshold = float(active["estimated_remaining_principal"].quantile(0.75)) if not active.empty else 0
    high_threshold = max(high_threshold, 1_000_000)

    priority_rows = []
    for _, row in loan.iterrows():
        label, explanation, score = priority_label(row, high_threshold)
        priority_rows.append((label, explanation, score))

    priorities = loan.copy()
    priorities[["priority_label", "priority_explanation", "priority_score"]] = pd.DataFrame(priority_rows, index=priorities.index)
    priorities = priorities.sort_values(["priority_score", "estimated_remaining_principal"], ascending=False)

    export_cols = [
        "loan_display_id",
        "borrower_display_id",
        "priority_label",
        "priority_explanation",
        "priority_score",
        "estimated_remaining_principal",
        "principal_repayment_rate",
        "late_installment_count",
        "max_days_late",
        "average_days_late",
        "penalty_paid",
        "loan_type",
        "district",
        "village",
        "city_regency",
        "occupation_category",
        "gender",
        "age_band",
        "loan_amount",
        "principal_repaid",
        "total_collected",
        "latest_payment_date",
        "latest_due_date",
        "paid_off_flag",
        "status",
        "borrower_loan_count",
        "repeat_borrower_flag",
    ]

    summary = (
        priorities.groupby("priority_label")
        .agg(
            loan_count=("loan_id", "nunique"),
            borrower_count=("borrower_id", "nunique"),
            estimated_remaining_principal=("estimated_remaining_principal", "sum"),
            late_loans=("has_late_payment", "sum"),
            penalty_loans=("has_penalty", "sum"),
            average_days_late=("average_days_late", "mean"),
        )
        .reset_index()
    )

    high = priorities[priorities["priority_label"] == "High Collection Priority"]
    top_districts = (
        high.groupby("district")
        .agg(loan_count=("loan_id", "nunique"), estimated_remaining_principal=("estimated_remaining_principal", "sum"))
        .reset_index()
        .sort_values("estimated_remaining_principal", ascending=False)
        .head(15)
    )
    top_occupations = (
        high.groupby("occupation_category")
        .agg(loan_count=("loan_id", "nunique"), estimated_remaining_principal=("estimated_remaining_principal", "sum"))
        .reset_index()
        .sort_values("estimated_remaining_principal", ascending=False)
        .head(15)
    )

    return {
        "framework": {
            "name": "Transparent rules-based collection prioritization framework",
            "methodology_note": "Collection Priority is a transparent, rules-based flag for collections review. It is not a machine learning model and not a validated credit risk score.",
            "help_text": "These labels help prioritize collections review and should not be interpreted as an official default probability, credit score, or regulatory risk rating.",
            "high_priority_label": "High Collection Priority",
            "medium_priority_label": "Medium Collection Priority",
            "low_priority_label": "Low Collection Priority",
            "high_priority_rule": "Estimated Remaining Principal > 0, late-payment activity exists, and at least one stronger signal is present: remaining principal is in the top quartile for this export, max days late is at least 30, or penalty activity exists.",
            "medium_priority_rule": "Estimated Remaining Principal > 0, but the stronger high-priority conditions are weaker or absent.",
            "low_priority_rule": "Paid off, no estimated remaining principal, or no major late/penalty/unpaid-principal concern.",
            "high_remaining_threshold": high_threshold,
        },
        "summary_by_priority": records(summary),
        "top_districts_high_priority": records(top_districts),
        "top_occupations_high_priority": records(top_occupations),
        "loans": records(priorities[export_cols]),
    }


def build_borrower_segments(loan: pd.DataFrame, borrowers: pd.DataFrame, demographics: pd.DataFrame, profile_segments: pd.DataFrame, distribution: pd.DataFrame) -> dict[str, Any]:
    borrower_type = (
        loan.assign(borrower_segment=np.where(loan["borrower_loan_count"] > 1, "Repeat borrower", "First-time borrower"))
        .groupby("borrower_segment")
        .agg(
            borrower_count=("borrower_id", "nunique"),
            loan_count=("loan_id", "nunique"),
            total_disbursed=("loan_amount", "sum"),
            principal_repaid=("principal_repaid", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "sum"),
            late_loans=("has_late_payment", "sum"),
            penalty_loans=("has_penalty", "sum"),
        )
        .reset_index()
    )
    borrower_type["principal_repayment_rate"] = borrower_type["principal_repaid"] / borrower_type["total_disbursed"]
    borrower_type["late_loan_rate"] = borrower_type["late_loans"] / borrower_type["loan_count"]
    borrower_type["penalty_loan_rate"] = borrower_type["penalty_loans"] / borrower_type["loan_count"]

    loan_count_distribution = (
        loan.groupby("borrower_id")["loan_id"]
        .nunique()
        .value_counts()
        .rename_axis("borrower_loan_count")
        .reset_index(name="borrower_count")
        .sort_values("borrower_loan_count")
    )
    loan_count_distribution["distribution_type"] = "borrower_loan_count"

    repeat_summary = borrowers[borrowers["section"] == "repeat_borrower_summary"].copy()
    repeat_summary = repeat_summary.drop(columns=[col for col in ["borrower_id"] if col in repeat_summary.columns])

    return {
        "repeat_summary": records(repeat_summary),
        "borrower_type_segments": records(borrower_type),
        "loan_count_distribution": records(loan_count_distribution),
        "demographics": records(demographics),
        "profile_segments": records(profile_segments),
    }


def build_geography(geo: pd.DataFrame, priorities: dict[str, Any]) -> dict[str, Any]:
    return {
        "district_summary": records(geo[(geo["section"] == "district_summary") & (geo["geographic_field"] == "district")]),
        "village_summary": records(geo[(geo["section"] == "village_summary") & (geo["geographic_field"] == "village")]),
        "city_regency_summary": records(geo[(geo["section"] == "city_regency_summary") & (geo["geographic_field"] == "city_regency")]),
        "ranked_views": records(geo[geo["section"].astype("string").str.contains("top", na=False)]),
        "collection_priority_top_districts": priorities["top_districts_high_priority"],
    }


def build_occupation(occupation: pd.DataFrame, standardization: pd.DataFrame, loan: pd.DataFrame) -> dict[str, Any]:
    category = occupation[occupation["section"] == "occupation_category_summary"].copy()
    penalty = (
        loan.groupby("occupation_category")
        .agg(penalty_loans=("has_penalty", "sum"), loan_count=("loan_id", "nunique"))
        .reset_index()
    )
    penalty["penalty_loan_rate"] = np.where(penalty["loan_count"] > 0, penalty["penalty_loans"] / penalty["loan_count"], 0)
    category = category.merge(penalty[["occupation_category", "penalty_loans", "penalty_loan_rate"]], on="occupation_category", how="left")

    review_values = (
        standardization[standardization["needs_occupation_review"].fillna(False).astype(bool)]
        .sort_values(["borrower_count", "loan_count"], ascending=False)
        .head(150)
        .copy()
    )
    for col in ["occupation_raw", "occupation_clean"]:
        if col in review_values.columns:
            review_values[col] = review_values[col].map(mask_numeric_review_value)
    rule_summary = (
        standardization.groupby(["occupation_standardization_rule", "occupation_category", "needs_occupation_review"], dropna=False)
        .agg(
            raw_value_count=("occupation_raw", "count"),
            source_rows=("source_rows", "sum") if "source_rows" in standardization.columns else ("borrower_count", "sum"),
            source_member_count=("source_member_count", "sum") if "source_member_count" in standardization.columns else ("borrower_count", "sum"),
            borrower_count=("borrower_count", "sum"),
            loan_count=("loan_count", "sum"),
            total_disbursed=("total_disbursed", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "sum"),
        )
        .reset_index()
        .sort_values("borrower_count", ascending=False)
    )

    return {
        "category_summary": records(category),
        "top_views": records(occupation[occupation["section"].astype("string").str.contains("top", na=False)]),
        "values_needing_review": records(review_values),
        "standardization_rule_summary": records(rule_summary),
        "methodology_note": "Occupation categories are rule-based and reviewable; valid occupations are mapped to the closest analytical category where possible.",
    }


def anonymize_loan_examples(value: Any, loan_id_map: dict[str, str]) -> Any:
    if is_missing(value):
        return None
    examples = [item.strip() for item in str(value).split(",") if item.strip()]
    if not examples:
        return None
    return ", ".join(loan_id_map.get(example, "Anonymized loan ID") for example in examples)


def build_quality(workbook: Path, loan_id_map: dict[str, str]) -> dict[str, Any]:
    quality = read_sheet(workbook, "Data_Quality_Report")
    member_quality = read_sheet(workbook, "Member_Data_Quality")
    validation = read_sheet(workbook, "Loan_Balance_Validation")
    validation_summary = validation[validation["record_type"] == "summary"]
    validation_summary = validation_summary.drop(columns=[col for col in ["loan_id", "borrower_id"] if col in validation_summary.columns])
    if "loan_id_examples" in validation_summary.columns:
        validation_summary = validation_summary.copy()
        validation_summary["loan_display_id_examples"] = validation_summary["loan_id_examples"].map(
            lambda value: anonymize_loan_examples(value, loan_id_map)
        )
        validation_summary = validation_summary.drop(columns=["loan_id_examples"])
    automation = read_sheet(workbook, "Automation_Log")
    data_dictionary = read_sheet(workbook, "Data_Dictionary")

    warning_count = int((quality["severity"].astype("string").str.lower().isin(["warning", "warn", "error"])).sum())
    member_warning_count = int((member_quality["severity"].astype("string").str.lower().isin(["warning", "warn", "error"])).sum())
    validation_issue_count = int(pd.to_numeric(validation_summary["issue_count"], errors="coerce").fillna(0).sum())
    quality_public = sanitize_public_frame(quality)
    member_quality_public = sanitize_public_frame(member_quality)
    validation_summary_public = sanitize_public_frame(validation_summary)

    return {
        "summary_cards": {
            "data_quality_warning_count": warning_count,
            "member_quality_warning_count": member_warning_count,
            "balance_validation_issue_count": validation_issue_count,
            "data_dictionary_columns": int(len(data_dictionary)),
        },
        "data_quality_report": records(quality_public),
        "member_data_quality": records(member_quality_public),
        "loan_balance_validation_summary": records(validation_summary_public),
        "automation_log": records(sanitize_public_frame(automation)),
        "privacy_controls": [
            "Borrower names are not exported to dashboard JSON.",
            "Direct contact details are not exported to dashboard JSON.",
            "Full location details and exact birth dates are not exported to dashboard JSON.",
            "Raw operational borrower and loan identifiers are replaced with stable display identifiers such as Borrower_000001 and Loan_000001.",
            "Gender codes were translated for dashboard readability: L = Male, P = Female.",
            LATEST_MONTH_PARTIAL_NOTE,
        ],
    }


def prepare_kpi_definitions(kpi_definitions: pd.DataFrame) -> pd.DataFrame:
    kpi_definitions = kpi_definitions.copy()
    if {"kpi_name", "notes_limitations"}.issubset(kpi_definitions.columns):
        mask = kpi_definitions["kpi_name"].eq("estimated_remaining_principal")
        kpi_definitions.loc[mask, "notes_limitations"] = ESTIMATED_REMAINING_PRINCIPAL_DEFINITION
    return sanitize_public_frame(kpi_definitions)


def assert_no_pii_keys(output_dir: Path) -> list[str]:
    violations: list[str] = []
    for path in output_dir.glob("*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        stack = [payload]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                for key, value in item.items():
                    low = key.lower()
                    if any(fragment in low for fragment in SENSITIVE_FIELD_FRAGMENTS):
                        violations.append(f"{path.name}: {key}")
                    stack.append(value)
            elif isinstance(item, list):
                stack.extend(item)
    return violations


def assert_no_raw_operational_ids(output_dir: Path, raw_loan_ids: set[str], raw_borrower_ids: set[str]) -> list[str]:
    violations: list[str] = []
    raw_values = raw_loan_ids | raw_borrower_ids
    for path in output_dir.glob("*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        stack: list[tuple[str, Any]] = [(path.name, payload)]
        while stack:
            location, item = stack.pop()
            if isinstance(item, dict):
                for key, value in item.items():
                    if key in RAW_ID_KEY_NAMES:
                        violations.append(f"{path.name}: raw ID key '{key}'")
                    stack.append((f"{location}.{key}", value))
            elif isinstance(item, list):
                for index, value in enumerate(item):
                    stack.append((f"{location}[{index}]", value))
            elif isinstance(item, str) and item in raw_values:
                violations.append(f"{location}: raw operational ID value")
    return violations


def main() -> None:
    args = parse_args()
    workbook = args.workbook.resolve()
    output_dir = args.output_dir.resolve()
    public_root = (ROOT / "dashboard" / "public").resolve()
    if output_dir == public_root or public_root in output_dir.parents:
        raise ExportError("Company-derived exports cannot be written to dashboard/public. Use output/dashboard_data_private; generate public assets with scripts/generate_synthetic_demo.py.")
    xl = validate_workbook(workbook)

    print(f"Reading workbook: {workbook}")
    cleaned = read_sheet(workbook, "Cleaned_Data", usecols=CLEANED_USECOLS)
    loan = build_loan_level(cleaned)
    loan, loan_id_map, borrower_id_map = attach_display_ids(loan)

    monthly_eda = read_sheet(workbook, "EDA_Monthly_Trends")
    repayment_eda = read_sheet(workbook, "EDA_Repayment_or_Installments")
    loan_type_perf = add_penalty_rates(read_sheet(workbook, "EDA_Loan_Type_Performance"), loan)
    borrowers = read_sheet(workbook, "EDA_Borrowers")
    demographics = read_sheet(workbook, "EDA_Member_Demographics")
    profile_segments = read_sheet(workbook, "EDA_Member_Profile_Segments")
    demographics, profile_segments = translate_gender_exports(demographics, profile_segments)
    distribution = read_sheet(workbook, "EDA_Loan_Distribution")
    geography = read_sheet(workbook, "EDA_Geographic_Analysis")
    occupation = read_sheet(workbook, "EDA_Occupation_Analysis")
    standardization = read_sheet(workbook, "Occupation_Standardization")
    kpi_definitions = read_sheet(workbook, "KPI_Definitions")
    assumptions = read_sheet(workbook, "Assumptions_and_Limitations")

    output_dir.mkdir(parents=True, exist_ok=True)
    collection = build_collection_priorities(loan)

    payloads = {
        "portfolio_summary.json": build_summary(cleaned, loan, loan_type_perf, xl.sheet_names),
        "monthly_trends.json": build_monthly(cleaned, loan, monthly_eda, repayment_eda),
        "loan_type_performance.json": {
            "note": "loan_type/Dvs is product type, not branch.",
            "scorecard": records(loan_type_perf.sort_values("loan_type")),
        },
        "collection_priorities.json": collection,
        "borrower_segments.json": build_borrower_segments(loan, borrowers, demographics, profile_segments, distribution),
        "geography_summary.json": build_geography(geography, collection),
        "occupation_summary.json": build_occupation(occupation, standardization, loan),
        "data_quality_summary.json": build_quality(workbook, loan_id_map),
        "kpi_definitions.json": {"definitions": records(prepare_kpi_definitions(kpi_definitions))},
        "assumptions.json": {
            "assumptions": records(sanitize_public_frame(assumptions)),
            "estimated_remaining_principal_definition": ESTIMATED_REMAINING_PRINCIPAL_DEFINITION,
            "latest_month_partial_note": LATEST_MONTH_PARTIAL_NOTE,
        },
    }

    for file_name, payload in payloads.items():
        write_json(output_dir / file_name, payload)

    pii_violations = assert_no_pii_keys(output_dir)
    if pii_violations:
        raise ExportError("PII-like exported key(s) detected: " + "; ".join(pii_violations))
    id_violations = assert_no_raw_operational_ids(output_dir, set(loan_id_map), set(borrower_id_map))
    if id_violations:
        raise ExportError("Raw operational ID(s) detected in dashboard JSON: " + "; ".join(id_violations[:20]))

    summary = payloads["portfolio_summary.json"]["kpis"]
    print("\nGenerated dashboard data files:")
    for file_name in sorted(payloads):
        path = output_dir / file_name
        print(f"- {path.name}: {path.stat().st_size:,} bytes")
    print("\nKPI baseline:")
    for key in [
        "total_disbursed",
        "total_collected",
        "principal_repaid",
        "estimated_remaining_principal",
        "loan_count",
        "borrower_count",
        "principal_repayment_rate",
        "active_loans",
        "late_loan_rate",
        "penalty_loan_rate",
    ]:
        print(f"- {key}: {summary[key]}")
    print("\nPII key check: passed")
    print("Raw operational ID check: passed")


if __name__ == "__main__":
    try:
        main()
    except ExportError as exc:
        raise SystemExit(f"Export failed: {exc}") from exc
