#!/usr/bin/env python3
"""
Portfolio-ready microfinance Excel analytics pipeline.

This script turns two raw Excel exports into a reproducible cleaned/EDA workbook:

1. input/historis.xlsx
2. input/data anggota jatiwangi.xlsx

No external occupation mapping workbook is required. Occupation standardization is
performed in code using transparent Indonesian keyword rules.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pandas.api.types import CategoricalDtype, PeriodDtype
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = ROOT / "input"
DEFAULT_HISTORY_FILE = DEFAULT_INPUT_DIR / "historis.xlsx"
DEFAULT_MEMBER_FILE = DEFAULT_INPUT_DIR / "data anggota jatiwangi.xlsx"
DEFAULT_OUTPUT_FILE = ROOT / "output" / "microfinance_cleaned_eda.xlsx"
MIN_SEGMENT_BORROWERS = 20
MIN_SEGMENT_LOANS = 20


HISTORY_COLUMN_MAP = {
    "Kode Anggota": "borrower_id",
    "Nama Anggota": "borrower_name",
    "No Janji Pinj.": "loan_id",
    "Tgl Pinj": "loan_date",
    "Dvs": "loan_type",
    "Jns": "loan_subtype",
    "Nilai Pinjaman": "loan_amount",
    "Bunga/Bl": "interest_rate_monthly",
    "JkWkt": "term_months",
    "No.Angsuran": "installment_id",
    "Tgl.Byr": "payment_date",
    "Tgl Jtp": "due_date",
    "Telat(hari)": "days_late",
    "ke": "installment_period",
    "By.Pokok": "principal_paid",
    "By.Bunga": "interest_paid",
    "By.Denda": "penalty_paid",
    "B.P.": "admin_or_other_fee",
    "Byr dg Ttpn": "paid_with_deposit",
    "Total Bayar": "total_paid",
    "Patk": "collector_code",
}


MEMBER_COLUMN_CANDIDATES = {
    "borrower_id": ["No Anggota", "No. Anggota", "Member No.", "Kode Anggota"],
    "member_name": ["N A M A", "NAMA", "Nama", "Name"],
    "member_address": ["A L A M A T", "ALAMAT", "Address"],
    "village": ["Kelurahan", "Desa", "Village / Urban Ward"],
    "district": ["Kecamatan", "District / Subdistrict"],
    "city_regency": ["Kota/Kab", "Kota/Kabupaten", "City / Regency"],
    "phone_number": ["No.Tlp/HP", "No Tlp/HP", "Phone / Mobile No."],
    "date_of_birth": ["TglLahir", "Tanggal Lahir", "Date of Birth"],
    "gender": ["JnsKlmn", "Jenis Kelamin", "Gender"],
    "occupation_raw": ["Pekerjaan", "Occupation"],
}


LOAN_TYPE_DESCRIPTIONS = {
    "KF": "Kredit Flat: principal and interest are paid every installment.",
    "KM": "Kredit Menurun: interest is paid during installments and principal is primarily paid at the end.",
    "BREG": "Balloon repayment: principal and interest are paid at the end.",
}


OCCUPATION_RULES = [
    (
        "Healthcare",
        "healthcare_keywords",
        [
            "BIDAN",
            "PERAWAT",
            "DOKTER",
            "MANTRI",
            "APOTEKER",
            "FARMASI",
            "TENAGA KESEHATAN",
            "KESEHATAN",
            "KARY KLINIK",
            "KLINIK",
            "KARY PUSKESMAS",
            "PUSKESMAS",
            "KARY APOTEK",
            "APOTEK",
            "KARY OPTIK",
            "OPTIK",
            "RADIOGRAFI",
            "OB RSUD",
            "RSUD",
            "DINKES",
            "KARY RS",
            "RS MAJALENGKA",
            "RS CIDERES",
        ],
    ),
    ("Security", "security_keywords", ["SECURITY", "SATPAM", "SATPAM PP", "LINMAS", "AVSEC"]),
    (
        "Government / Public Sector",
        "government_public_sector_keywords",
        [
            "KEPALA DESA",
            "KADES",
            "PERANGKAT DESA",
            "PNS",
            "ASN",
            "PEGAWAI NEGERI",
            "TNI",
            "POLRI",
            "POLISI",
            "GURU PNS",
            "HONORER DESA",
            "HONORER PSDA",
            "STAF PSDA",
            "PSDA",
            "APARATUR",
            "SATPOL PP",
            "KARY KEMENAG",
            "KEMENAG",
            "KUA",
            "PENYULUH DI KUA",
            "PENYULUH",
            "DINAS LINGKUNGAN",
            "P3K",
            "PPPK",
        ],
    ),
    (
        "Education",
        "education_keywords",
        [
            "GURU",
            "DOSEN",
            "PENGAJAR",
            "HONORER SEKOLAH",
            "TENAGA PENDIDIK",
            "KEPALA SEKOLAH",
            "TUTOR",
            "MAHASISWA",
            "MAHASISWI",
            "KARY TK",
            "KARY MADRASAH",
            "MADRASAH",
            "USTADZ",
            "USTADZAH",
            "MUBALIGH",
            "TU SMP",
            "TU SMA",
            "SMP",
            "KULIAH",
        ],
    ),
    (
        "Agriculture / Livestock",
        "agriculture_livestock_keywords",
        [
            "PETERNAK",
            "PETERNAK AYAM",
            "TERNAK AYAM",
            "TERNAK",
            "KAMBING",
            "SAPI",
            "IKAN",
            "PERIKANAN",
            "NELAYAN",
            "PETANI",
            "PETNI",
            " TANI",
            "BURUH TANI",
            "PERTANIAN",
            "KEBUN",
            "PEKEBUN",
            "PERKEBUNAN",
            "PETERNAKAN",
            "PEMELIHARAAN MANGGA",
            "PENGGILING BERAS",
        ],
    ),
    (
        "Construction / Skilled Trades",
        "construction_skilled_trades_keywords",
        [
            "KONTRAKTOR",
            "KONTRUKSI",
            "KONSTRUKSI",
            "PEMBORONG",
            "BANGUNAN",
            "MEMBUAT BATA",
            "PEMBUAT BATU",
            "PEMBUAT BATA",
            "TUKANG KAYU",
            "TUKANG BATU",
            "TUKANG BANGUNAN",
            "BURUH BANGUNAN",
            "MANDOR",
            "BENGKEL",
            "MEKANIK",
            "TEKNISI",
            "LAS",
            "LISTRIK",
            "INTERIOR",
            "KARY KUSEN",
            "TUKANG BAJA RINGAN",
            "BAJA RINGAN",
            "MEBEL",
            "MEBEUL",
            "PROYEK",
            "KULI BANGUNAN",
        ],
    ),
    (
        "Transportation / Delivery",
        "transportation_delivery_keywords",
        [
            "KURIR",
            "OJEK",
            "OJEG",
            "OJOL",
            "GOJEK",
            "GRAB",
            "SOPIR",
            "SUPIR",
            "DRIVER",
            "ANGKOT",
            "TRANSPORT",
            "TRAVEL",
            "EKSPEDISI",
            "EXPEDISI",
            "SICEPAT",
            "PENGIRIMAN",
            "KARY JNE",
            "JNE",
            "PELAUT",
            "PELAYARAN",
            "KENEK BUS",
            "PEGAWAI BANDARA",
            "BANDARA",
        ],
    ),
    (
        "Services",
        "services_keywords",
        [
            "PANGKAS RAMBUT",
            "SALON",
            "PENJAHIT",
            "TUKANG JAHIT",
            "MENJAHIT",
            "LAUNDRY",
            "CUCI",
            "JASA",
            "SERVICE",
            "SERVIS",
            "ART",
            "PEMBANTU",
            "KARYAWAN TOKO",
            "TUKANG CUKUR",
            "CUKUR",
            "PANGKAS",
            "PENCUKUR",
            "TUKANG PIJIT",
            "PIJIT",
            "RIAS PENGANTIN",
            "DEKORASI",
            "PENDEKOR",
            "FOTOGRAFER",
            "MUA",
            "PERIAS",
            "PENATA RIAS",
            "CATERING",
            "EDITOR",
            "DESAIN GRAFIS",
            "KONTEN KREATOR",
            "ATLIT",
            "ATLET",
            "PELATIH RENANG",
            "PELATIH KARATE",
            "PENYANYI",
            "SENIMAN",
            "PERCETAKAN",
            "VENDOR",
            "WARTAWAN",
            "KAROKE",
            "KARAOKE",
            "RUMAH MAKAN",
            "DI RM",
            "PENGRAJIN",
            "PENGERAJIN",
            "TAMBAL BAN",
            "TUKANG PARKIR",
        ],
    ),
    (
        "Trading / Small Business",
        "trading_small_business_keywords",
        [
            "DAGANG",
            "PEDAGANG",
            "PERDAGANGAN",
            "WARUNG",
            "TOKO",
            "JUALAN",
            "PENJUAL",
            "KREDITAN",
            "KRIDITAN",
            "KREDIT BARANG",
            "KREDIT PAKAIAN",
            "JUAL BELI",
            "JUAL BELI HP",
            "JUAL BELI MOTOR",
            "JUAL CEMILAN",
            "JUAL MAKANAN",
            "JUAL SAYUR",
            "WIRASWASTA",
            "WIRAUSAHA",
            "WIRASWATA",
            "WIRASWSTA",
            "USAHA",
            "KONVEKSI",
            "SALES",
            "AGEN BRI LINK",
            "BRI LINK",
            "DISTRIBUTOR",
            "DEALER TELKOM",
            "KONTER HP",
            "JAGA KONTER",
            "KLONTONGAN",
            "KELONTONGAN",
            "KLONTONG",
            "SEMBAKO",
            "GORENGAN",
            "PENJAGA STAND ES",
            "STAND ES",
            "PENGUSAHA BATA",
            "PENGUSAHA GENTENG",
            "KARY ELPIJI",
            "ELPIJI",
            "WIFI INDOSAT",
            "ONLINE SHOP",
            "PUNYA KONTRAKAN",
            "PUNYA KOSAN",
            "PUNYA RENTAL",
            "USAHA CETAK BATA",
            "CETAK BATA",
        ],
    ),
    (
        "Employee / Private Sector",
        "employee_private_sector_keywords",
        [
            "KARYAWAN",
            "KARYWAN",
            "KARYAWAT",
            "PEGAWAI SWASTA",
            "PEGAWAI KOPERASI",
            "SWASTA",
            "SWSATA",
            "SWASATA",
            "HONOR",
            "HONORER",
            "PHL",
            "STAFF",
            "STAF",
            "STAP",
            "STAF TU",
            "STAP TU",
            "KARY TU",
            "BURUH PABRIK",
            "OPERATOR",
            "PABRIK",
            "KRY",
            "KRY HONORER",
            "KARY HONOR",
            "KARY HONORER",
            "KARY PT",
            "KARYAWAN PT",
            "KARY BUMN",
            "KARY BUMD",
            "KARY GARMENT",
            "KARY MBG",
            "KARY GARMEN",
            "KARY NABATI",
            "KARY JNT",
            "KARY SPBU",
            "KARY WIKA",
            "KARY BSI",
            "KARY CDA",
            "KARY INDOMART",
            "KARY ROCKET CHICKEN",
            "KARY DIAMOND",
            "KARY DIAMAOND",
            "KARY LETTEK",
            "KARY WARTEG",
            "KARYAWAT PT",
            "KARY UD",
            "KARY DELTA",
            "KARY ADIRA",
            "KARY SLI",
            "KARY SHOWTOON",
            "KARY KOPERASI",
            "KARY KOPERASI KOMIDA",
            "KARY BUTIK",
            "MARKETING",
            "MARKETING PERUM",
            "MARKETING BIP",
            "KASIR",
            "BANK MANDIRI",
            "KARY BANK",
            "KARY PLN",
            "PLN",
            "GUDANG BUKU",
            "SPG",
            "KERJA DI MEBEL",
            "INDUSTRI",
            "PT GISTEK",
            "KARY KHL",
            "TKW",
            "PEKERJA",
            "TENAGA KERJA",
            "BHL",
            "BURUH",
        ],
    ),
    ("Homemaker", "homemaker_keywords", ["IBU RUMAH TANGGA", "IRT", "1RT", "IRTA", "IRTUH", "URT", "RUMAH TANGGA", "MENGURUS RUMAH", "MENGURUS ANAK"]),
    ("Student", "student_keywords", ["SISWA", "PELAJAR", "MAHASISWA", "SANTRI"]),
    ("Retired / Unemployed", "retired_unemployed_keywords", ["PENSIUN", "PENSIUNAN", "TIDAK BEKERJA", "MENGANGGUR", "BELUM BEKERJA", "BELUM"]),
]


AMBIGUOUS_OCCUPATION_RULES = [
    ("Agriculture / Livestock", "ambiguous_livestock_keyword_review", ["AYAM"]),
]


LOCATION_ONLY_OCCUPATION_VALUES = {
    "MAJALENGKA",
    "CIREBON",
    "LIGUNG",
    "PALABUAN",
}


UNCLEAR_OCCUPATION_VALUES = {
    "MRT",
    "HL",
    "IING",
    "PJTK",
    "SPO",
    "NHL",
    "WO",
    "PAKSEL",
}


UNKNOWN_OCCUPATION_VALUES = {
    "",
    "-",
    ".",
    "0",
    "00",
    "N/A",
    "NA",
    "NAN",
    "NONE",
    "NULL",
    "TIDAK ADA",
    "TIDAK DIKETAHUI",
    "UNKNOWN",
    "LAINNYA",
    "LAIN-LAIN",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build the microfinance cleaned EDA Excel workbook.")
    parser.add_argument("--history-file", type=Path, default=DEFAULT_HISTORY_FILE, help="Path to historis.xlsx.")
    parser.add_argument("--member-file", type=Path, default=DEFAULT_MEMBER_FILE, help="Path to data anggota jatiwangi.xlsx.")
    parser.add_argument("--output-file", type=Path, default=DEFAULT_OUTPUT_FILE, help="Path for generated workbook.")
    return parser.parse_args()


def validate_required_files(history_file: Path, member_file: Path) -> None:
    missing = []
    if not history_file.exists():
        missing.append(("history file", history_file))
    if not member_file.exists():
        missing.append(("member file", member_file))
    if missing:
        print("Required input file(s) are missing:\n", file=sys.stderr)
        for label, path in missing:
            print(f"- Missing {label}: {path}", file=sys.stderr)
        print("\nPlace the files here:", file=sys.stderr)
        print("- input/historis.xlsx", file=sys.stderr)
        print("- input/data anggota jatiwangi.xlsx", file=sys.stderr)
        print("\nOr run with explicit paths:", file=sys.stderr)
        print(
            'python scripts/build_microfinance_excel_pipeline.py --history-file "/path/to/historis.xlsx" '
            '--member-file "/path/to/data anggota jatiwangi.xlsx" '
            '--output-file "output/microfinance_cleaned_eda.xlsx"',
            file=sys.stderr,
        )
        raise SystemExit(1)


def snake_case(value: str) -> str:
    value = str(value).strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    value = re.sub(r"_+", "_", value)
    return value.strip("_")


def normalize_text(value: Any, uppercase: bool = False) -> str | pd.NA:
    if pd.isna(value):
        return pd.NA
    text = str(value).replace("\u00a0", " ").strip()
    text = re.sub(r"\s+", " ", text)
    if text == "" or text.lower() in {"nan", "none", "null"}:
        return pd.NA
    return text.upper() if uppercase else text


def clean_text_series(series: pd.Series, uppercase: bool = False) -> pd.Series:
    return series.map(lambda value: normalize_text(value, uppercase=uppercase)).astype("string")


def find_header_row(excel_file: Path, sheet_name: str, required_headers: set[str], max_scan_rows: int = 30) -> int:
    preview = pd.read_excel(excel_file, sheet_name=sheet_name, header=None, nrows=max_scan_rows)
    for idx, row in preview.iterrows():
        values = {str(value).replace("\u00a0", " ").strip() for value in row.dropna().tolist()}
        if required_headers.issubset(values):
            return int(idx)
    return 0


def parse_interest_rate(value: Any) -> float:
    if pd.isna(value):
        return np.nan
    if isinstance(value, str):
        cleaned = value.replace("\u00a0", "").replace("%", "").replace(",", ".").strip()
        if cleaned == "":
            return np.nan
        try:
            parsed = float(cleaned)
        except ValueError:
            return np.nan
        return parsed / 100 if parsed > 1 else parsed
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return np.nan
    return parsed / 100 if parsed > 1 else parsed


def load_history_data(history_file: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    excel_file = pd.ExcelFile(history_file)
    sheet_name = excel_file.sheet_names[0]
    header_row = find_header_row(history_file, sheet_name, {"Kode Anggota", "No Janji Pinj."})
    raw = pd.read_excel(history_file, sheet_name=sheet_name, header=header_row)
    metadata = {
        "history_file_name": history_file.name,
        "history_sheet_name": sheet_name,
        "history_header_row": header_row + 1,
        "history_raw_rows": len(raw),
        "history_raw_columns": len(raw.columns),
        "generated_at": datetime.now(),
    }
    return raw, metadata


def clean_history_data(raw_history: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    original_columns = list(raw_history.columns)
    cleaned = raw_history.rename(columns={col: HISTORY_COLUMN_MAP.get(str(col).strip(), snake_case(col)) for col in raw_history.columns})
    column_mapping = pd.DataFrame(
        {
            "original_column_name": original_columns,
            "cleaned_column_name": [HISTORY_COLUMN_MAP.get(str(col).strip(), snake_case(col)) for col in original_columns],
        }
    )
    cleaned = cleaned.dropna(how="all").copy()

    for col in ["borrower_id", "borrower_name", "loan_id", "loan_type", "loan_subtype", "installment_id", "collector_code"]:
        if col in cleaned.columns:
            cleaned[col] = clean_text_series(cleaned[col], uppercase=col in {"borrower_id", "loan_id", "loan_type", "loan_subtype"})

    if "borrower_id" in cleaned.columns:
        cleaned = cleaned[cleaned["borrower_id"].ne("KODE ANGGOTA")]
    if "loan_id" in cleaned.columns:
        cleaned = cleaned[cleaned["loan_id"].notna()]
    if "loan_type" in cleaned.columns:
        cleaned = cleaned[cleaned["loan_type"].isin(["KF", "KM", "BREG"])]

    for col in ["loan_date", "payment_date", "due_date"]:
        if col in cleaned.columns:
            cleaned[col] = pd.to_datetime(cleaned[col], errors="coerce")

    for col in ["loan_amount", "principal_paid", "interest_paid", "penalty_paid", "admin_or_other_fee", "paid_with_deposit", "total_paid"]:
        if col in cleaned.columns:
            cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce").fillna(0)

    for col in ["term_months", "days_late", "installment_period"]:
        if col in cleaned.columns:
            cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    if "interest_rate_monthly" in cleaned.columns:
        cleaned["interest_rate_monthly"] = cleaned["interest_rate_monthly"].map(parse_interest_rate)

    # Public-facing output excludes borrower names for privacy.
    cleaned = cleaned.drop(columns=[col for col in ["borrower_name"] if col in cleaned.columns])
    return cleaned.reset_index(drop=True), column_mapping


def standardize_occupation(raw_occupation: Any) -> dict[str, Any]:
    raw = normalize_text(raw_occupation, uppercase=True)
    if pd.isna(raw):
        return {
            "occupation_clean": pd.NA,
            "occupation_category": "Other / Unknown",
            "occupation_standardization_rule": "missing_or_blank",
            "needs_occupation_review": True,
            "suggested_category": pd.NA,
        }

    clean = re.sub(r"[^A-Z0-9\s/-]", " ", str(raw))
    clean = re.sub(r"\s+", " ", clean).strip()
    replacements = {
        "I R T": "IRT",
        "IBU RT": "IBU RUMAH TANGGA",
        "RT": "RUMAH TANGGA",
        "RUNAH TANGG": "RUMAH TANGGA",
        "RUMAH TANGG": "RUMAH TANGGA",
        "KARY SWASTA": "KARYAWAN SWASTA",
        "KAR SWASTA": "KARYAWAN SWASTA",
        "KARY SWSATA": "KARYAWAN SWASTA",
        "SWSATA": "SWASTA",
        "SWASATA": "SWASTA",
        "KRY SWASTA": "KARYAWAN SWASTA",
        "KRY": "KARYAWAN",
        "KARYWAN": "KARYAWAN",
        "KARYAWAT": "KARYAWAN",
        "WIRASWASTA": "WIRAUSAHA",
        "WIRASWATA": "WIRAUSAHA",
        "WIRASWSTA": "WIRAUSAHA",
        "WIRASWASAT": "WIRAUSAHA",
        "WIRSWASTA": "WIRAUSAHA",
        "WIRASAWASTA": "WIRAUSAHA",
        "WIRASWASTA3": "WIRAUSAHA",
        "PRTANI": "PETANI",
        "PETNI": "PETANI",
        "BURH HARIAN": "BURUH HARIAN",
        "BUEUH HARIAN": "BURUH HARIAN",
        "PEDAGNAG": "PEDAGANG",
        "PEDGANG": "PEDAGANG",
        "PADAGANG": "PEDAGANG",
        "PEADAGANG": "PEDAGANG",
        "PEDANGANG": "PEDAGANG",
        "PEDAGANNG": "PEDAGANG",
        "KRIDITAN": "KREDITAN",
        "SUPIR": "SOPIR",
        "OJEG": "OJEK",
        "GOJEK": "OJEK",
        "GRAB BIKE": "OJEK",
        "GRABBIKE": "OJEK",
        "SATPAM PP": "SATPAM",
        "PEREANGKAT DESA": "PERANGKAT DESA",
        "PENGERAJIN": "PENGRAJIN",
        "ROATN": "ROTAN",
        "KOPRASI": "KOPERASI",
    }
    for old, new in replacements.items():
        clean = re.sub(rf"\b{re.escape(old)}\b", new, clean)

    if clean in UNKNOWN_OCCUPATION_VALUES:
        return {
            "occupation_clean": clean,
            "occupation_category": "Other / Unknown",
            "occupation_standardization_rule": "unknown_or_invalid_value",
            "needs_occupation_review": True,
            "suggested_category": pd.NA,
        }

    if re.fullmatch(r"\d+", clean):
        return {
            "occupation_clean": clean,
            "occupation_category": "Other / Unknown",
            "occupation_standardization_rule": "numeric_only_value",
            "needs_occupation_review": True,
            "suggested_category": pd.NA,
        }

    if clean in LOCATION_ONLY_OCCUPATION_VALUES:
        return {
            "occupation_clean": clean,
            "occupation_category": "Other / Unknown",
            "occupation_standardization_rule": "location_only_value",
            "needs_occupation_review": True,
            "suggested_category": pd.NA,
        }

    if clean in UNCLEAR_OCCUPATION_VALUES:
        return {
            "occupation_clean": clean,
            "occupation_category": "Other / Unknown",
            "occupation_standardization_rule": "unclear_acronym_or_value",
            "needs_occupation_review": True,
            "suggested_category": pd.NA,
        }

    padded = f" {clean} "
    for category, rule_name, keywords in OCCUPATION_RULES:
        for keyword in keywords:
            if keyword.startswith(" ") and keyword in padded:
                return {
                    "occupation_clean": clean,
                    "occupation_category": category,
                    "occupation_standardization_rule": rule_name,
                    "needs_occupation_review": False,
                    "suggested_category": category,
                }
            if re.search(rf"\b{re.escape(keyword.strip())}\b", clean):
                return {
                    "occupation_clean": clean,
                    "occupation_category": category,
                    "occupation_standardization_rule": rule_name,
                    "needs_occupation_review": False,
                    "suggested_category": category,
                }

    for category, rule_name, keywords in AMBIGUOUS_OCCUPATION_RULES:
        for keyword in keywords:
            if re.search(rf"\b{re.escape(keyword.strip())}\b", clean):
                return {
                    "occupation_clean": clean,
                    "occupation_category": category,
                    "occupation_standardization_rule": rule_name,
                    "needs_occupation_review": True,
                    "suggested_category": category,
                }

    return {
        "occupation_clean": clean,
        "occupation_category": "Other / Unknown",
        "occupation_standardization_rule": "no_confident_keyword_match",
        "needs_occupation_review": True,
        "suggested_category": pd.NA,
    }


def resolve_member_column(columns: list[str], candidates: list[str]) -> str | None:
    normalized = {str(col).replace("\u00a0", " ").strip().upper(): col for col in columns}
    for candidate in candidates:
        key = candidate.replace("\u00a0", " ").strip().upper()
        if key in normalized:
            return normalized[key]
    return None


def load_member_data(member_file: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    excel_file = pd.ExcelFile(member_file)
    sheet_name = excel_file.sheet_names[0]
    header_row = find_header_row(member_file, sheet_name, {"No Anggota", "Pekerjaan"})
    raw_member = pd.read_excel(member_file, sheet_name=sheet_name, header=header_row)
    raw_member = raw_member.dropna(how="all").copy()

    rename_map: dict[Any, str] = {}
    for clean_col, candidates in MEMBER_COLUMN_CANDIDATES.items():
        original = resolve_member_column(list(raw_member.columns), candidates)
        if original is not None:
            rename_map[original] = clean_col
    member = raw_member.rename(columns=rename_map)
    keep_cols = [
        "borrower_id",
        "member_name",
        "member_address",
        "village",
        "district",
        "city_regency",
        "phone_number",
        "date_of_birth",
        "gender",
        "occupation_raw",
    ]
    member = member[[col for col in keep_cols if col in member.columns]].copy()

    if "borrower_id" not in member.columns:
        raise ValueError("Could not identify borrower/member ID in member file. Expected a column like 'No Anggota'.")

    member["borrower_id"] = clean_text_series(member["borrower_id"], uppercase=True)
    member = member[member["borrower_id"].notna()]
    member = member[member["borrower_id"].ne("NO ANGGOTA")]

    for col in ["village", "district", "city_regency", "occupation_raw"]:
        if col in member.columns:
            member[col] = clean_text_series(member[col], uppercase=False)
    if "gender" in member.columns:
        member["gender"] = clean_text_series(member["gender"], uppercase=True)
        member["gender"] = member["gender"].replace(
            {
                "LAKI-LAKI": "L",
                "LELAKI": "L",
                "PRIA": "L",
                "PEREMPUAN": "P",
                "WANITA": "P",
            }
        )

    if "date_of_birth" in member.columns:
        member["date_of_birth"] = pd.to_datetime(member["date_of_birth"], errors="coerce")
        invalid_birth = member["date_of_birth"].notna() & (
            (member["date_of_birth"].dt.year < 1900) | (member["date_of_birth"] > pd.Timestamp.today())
        )
        member.loc[invalid_birth, "date_of_birth"] = pd.NaT
        member["birth_year"] = member["date_of_birth"].dt.year
        age = datetime.now().year - member["birth_year"]
        member["age_band"] = pd.cut(
            age,
            bins=[-np.inf, 24, 34, 44, 54, 64, np.inf],
            labels=["<=24", "25-34", "35-44", "45-54", "55-64", "65+"],
        )
    else:
        member["birth_year"] = np.nan
        member["age_band"] = pd.NA

    if "occupation_raw" not in member.columns:
        member["occupation_raw"] = pd.NA
    occupation_fields = member["occupation_raw"].map(standardize_occupation).apply(pd.Series)
    member = pd.concat([member, occupation_fields], axis=1)

    # Exclude PII from cleaned member table used downstream.
    public_member = member.drop(
        columns=[col for col in ["member_name", "member_address", "phone_number", "date_of_birth"] if col in member.columns]
    )
    public_member = public_member.drop_duplicates("borrower_id", keep="first").reset_index(drop=True)

    column_mapping = pd.DataFrame(
        [{"original_column_name": original, "cleaned_column_name": clean} for original, clean in rename_map.items()]
    )
    metadata = {
        "member_file_name": member_file.name,
        "member_sheet_name": sheet_name,
        "member_header_row": header_row + 1,
        "member_raw_rows": len(raw_member),
        "member_clean_rows": len(public_member),
        "duplicate_member_ids": int(public_member["borrower_id"].duplicated().sum()),
    }
    return public_member, column_mapping, metadata


def enrich_history_with_members(history: pd.DataFrame, member: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    enriched = history.merge(member, on="borrower_id", how="left", validate="many_to_one")
    matched = enriched["district"].notna().sum() if "district" in enriched.columns else 0
    history_ids = set(history["borrower_id"].dropna().unique())
    member_ids = set(member["borrower_id"].dropna().unique())
    info = {
        "member_match_rate": matched / len(enriched) if len(enriched) else 0,
        "unmatched_borrower_ids_in_history": len(history_ids - member_ids),
        "member_ids_with_no_history": len(member_ids - history_ids),
    }
    return enriched, info


def create_loan_level_table(cleaned: pd.DataFrame) -> pd.DataFrame:
    agg: dict[str, tuple[str, Any]] = {
        "borrower_id": ("borrower_id", "first"),
        "loan_date": ("loan_date", "first"),
        "loan_type": ("loan_type", "first"),
        "loan_subtype": ("loan_subtype", "first"),
        "loan_amount": ("loan_amount", "max"),
        "interest_rate_monthly": ("interest_rate_monthly", "first"),
        "term_months": ("term_months", "max"),
        "installment_rows": ("installment_id", "count"),
        "first_payment_date": ("payment_date", "min"),
        "latest_payment_date": ("payment_date", "max"),
        "first_due_date": ("due_date", "min"),
        "latest_due_date": ("due_date", "max"),
        "max_installment_period": ("installment_period", "max"),
        "principal_paid": ("principal_paid", "sum"),
        "interest_paid": ("interest_paid", "sum"),
        "penalty_paid": ("penalty_paid", "sum"),
        "admin_or_other_fee": ("admin_or_other_fee", "sum"),
        "paid_with_deposit": ("paid_with_deposit", "sum"),
        "total_paid": ("total_paid", "sum"),
        "late_installment_count": ("days_late", lambda s: int((s.fillna(0) > 0).sum())),
        "max_days_late": ("days_late", "max"),
        "average_days_late": ("days_late", "mean"),
    }
    for col in [
        "gender",
        "birth_year",
        "age_band",
        "village",
        "district",
        "city_regency",
        "occupation_clean",
        "occupation_category",
        "occupation_standardization_rule",
        "needs_occupation_review",
    ]:
        if col in cleaned.columns:
            agg[col] = (col, "first")

    loan = cleaned.groupby("loan_id", dropna=False).agg(**agg).reset_index()
    loan["raw_remaining_principal_before_clipping"] = loan["loan_amount"] - loan["principal_paid"]
    loan["estimated_remaining_principal"] = loan["raw_remaining_principal_before_clipping"].clip(lower=0)
    loan["principal_repayment_rate"] = np.where(loan["loan_amount"] > 0, loan["principal_paid"] / loan["loan_amount"], np.nan)
    loan["paid_off_flag"] = loan["estimated_remaining_principal"].le(0)
    loan["late_loan_flag"] = loan["late_installment_count"].gt(0)
    return loan


def add_derived_columns(cleaned: pd.DataFrame, loan: pd.DataFrame) -> pd.DataFrame:
    borrower_counts = loan.groupby("borrower_id")["loan_id"].nunique().rename("borrower_loan_count").reset_index()
    loan_sequence = (
        loan.sort_values(["borrower_id", "loan_date", "loan_id"])
        .assign(loan_sequence_number_per_borrower=lambda d: d.groupby("borrower_id").cumcount() + 1)
        [["loan_id", "loan_sequence_number_per_borrower"]]
    )
    loan = loan.merge(borrower_counts, on="borrower_id", how="left").merge(loan_sequence, on="loan_id", how="left")
    loan["repeat_borrower_flag"] = loan["borrower_loan_count"].gt(1)

    derived = cleaned.merge(
        loan[
            [
                "loan_id",
                "estimated_remaining_principal",
                "principal_repayment_rate",
                "paid_off_flag",
                "borrower_loan_count",
                "loan_sequence_number_per_borrower",
                "repeat_borrower_flag",
            ]
        ],
        on="loan_id",
        how="left",
    )
    derived["loan_year"] = derived["loan_date"].dt.year
    derived["loan_month"] = derived["loan_date"].dt.month
    derived["loan_quarter"] = derived["loan_date"].dt.to_period("Q").astype("string")
    derived["loan_month_year"] = derived["loan_date"].dt.to_period("M").astype("string")
    derived["payment_month_year"] = derived["payment_date"].dt.to_period("M").astype("string")
    derived["due_month_year"] = derived["due_date"].dt.to_period("M").astype("string")
    derived["loan_amount_bucket"] = pd.cut(
        derived["loan_amount"],
        [-np.inf, 2_500_000, 5_000_000, 10_000_000, 25_000_000, np.inf],
        labels=["<=2.5M", "2.5M-5M", "5M-10M", "10M-25M", ">25M"],
    )
    derived["term_bucket"] = pd.cut(
        derived["term_months"],
        [-np.inf, 3, 6, 12, 24, np.inf],
        labels=["<=3 months", "4-6 months", "7-12 months", "13-24 months", ">24 months"],
    )
    derived["interest_rate_bucket"] = pd.cut(
        derived["interest_rate_monthly"],
        [-np.inf, 0.02, 0.03, 0.04, 0.05, np.inf],
        labels=["<=2.0%", "2.0%-3.0%", "3.0%-4.0%", "4.0%-5.0%", ">5.0%"],
    )
    derived["principal_repayment_rate_bucket"] = pd.cut(
        derived["principal_repayment_rate"],
        [-np.inf, 0, 0.25, 0.5, 0.75, 0.999999, np.inf],
        labels=["0%", "1%-25%", "25%-50%", "50%-75%", "75%-99%", "100%+"],
    )
    derived["estimated_remaining_principal_bucket"] = pd.cut(
        derived["estimated_remaining_principal"],
        [-np.inf, 0, 2_500_000, 5_000_000, 10_000_000, 25_000_000, np.inf],
        labels=["0", "<=2.5M", "2.5M-5M", "5M-10M", "10M-25M", ">25M"],
    )
    derived["estimated_total_interest"] = derived["loan_amount"] * derived["interest_rate_monthly"] * derived["term_months"]
    derived["estimated_total_due"] = derived["loan_amount"] + derived["estimated_total_interest"]
    derived["estimated_monthly_installment"] = np.where(
        derived["term_months"].gt(0), derived["estimated_total_due"] / derived["term_months"], np.nan
    )
    derived["late_payment_flag"] = derived["days_late"].fillna(0).gt(0)
    derived["has_penalty_flag"] = derived["penalty_paid"].fillna(0).gt(0)
    derived["missing_due_date_flag"] = derived["due_date"].isna()
    derived["missing_payment_date_flag"] = derived["payment_date"].isna()
    return derived


def summarize_loan_group(loan: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    grouped = (
        loan.groupby(group_cols, dropna=False, observed=False)
        .agg(
            borrower_count=("borrower_id", "nunique"),
            loan_count=("loan_id", "nunique"),
            total_disbursed=("loan_amount", "sum"),
            average_loan_size=("loan_amount", "mean"),
            principal_repaid=("principal_paid", "sum"),
            interest_paid=("interest_paid", "sum"),
            penalty_paid=("penalty_paid", "sum"),
            total_paid=("total_paid", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "sum"),
            late_loans=("late_loan_flag", "sum"),
            average_days_late=("average_days_late", "mean"),
            repeat_borrower_count=("repeat_borrower_flag", "sum") if "repeat_borrower_flag" in loan.columns else ("borrower_id", "nunique"),
            needs_review_count=("needs_occupation_review", "sum") if "needs_occupation_review" in loan.columns else ("borrower_id", "nunique"),
        )
        .reset_index()
    )
    grouped["principal_repayment_rate"] = np.where(
        grouped["total_disbursed"] > 0, grouped["principal_repaid"] / grouped["total_disbursed"], np.nan
    )
    grouped["late_payment_rate"] = np.where(grouped["loan_count"] > 0, grouped["late_loans"] / grouped["loan_count"], np.nan)
    grouped["repeat_borrower_rate"] = np.where(
        grouped["borrower_count"] > 0, grouped["repeat_borrower_count"] / grouped["borrower_count"], np.nan
    )
    return grouped


def generate_monthly_trends(loan: pd.DataFrame) -> pd.DataFrame:
    monthly = summarize_loan_group(loan.assign(loan_month_year=loan["loan_date"].dt.to_period("M").astype("string")), ["loan_month_year"])
    monthly.insert(0, "section", "monthly_trends")
    yearly = summarize_loan_group(loan.assign(loan_year=loan["loan_date"].dt.year), ["loan_year"])
    yearly.insert(0, "section", "yearly_trends")
    return pd.concat([monthly, pd.DataFrame([{}]), yearly], ignore_index=True)


def generate_loan_type_performance(loan: pd.DataFrame) -> pd.DataFrame:
    output = summarize_loan_group(loan, ["loan_type"])
    output["loan_type_description"] = output["loan_type"].map(LOAN_TYPE_DESCRIPTIONS)
    return output


def generate_occupation_analysis(loan: pd.DataFrame) -> pd.DataFrame:
    by_category = summarize_loan_group(loan, ["occupation_category"])
    by_category.insert(0, "section", "occupation_category_summary")
    by_clean = summarize_loan_group(loan, ["occupation_category", "occupation_clean"])
    by_clean.insert(0, "section", "occupation_clean_summary")
    top_borrowers = by_clean.sort_values("borrower_count", ascending=False).head(25).assign(section="top_occupation_by_borrower_count")
    top_disbursed = by_clean.sort_values("total_disbursed", ascending=False).head(25).assign(section="top_occupation_by_total_disbursed")
    top_outstanding = by_clean.sort_values("estimated_remaining_principal", ascending=False).head(25).assign(section="top_occupation_by_estimated_remaining_principal")
    top_late = by_clean.sort_values(["late_loans", "average_days_late"], ascending=False).head(25).assign(section="top_occupation_by_late_loans")
    return pd.concat([by_category, pd.DataFrame([{}]), by_clean, pd.DataFrame([{}]), top_borrowers, top_disbursed, top_outstanding, top_late], ignore_index=True)


def generate_demographics(loan: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for col in ["gender", "age_band", "occupation_category"]:
        if col in loan.columns:
            frame = summarize_loan_group(loan, [col]).rename(columns={col: "segment_value"})
            frame.insert(0, "segment_field", col)
            frames.append(frame)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def generate_geographic_analysis(loan: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for col in ["village", "district", "city_regency"]:
        if col in loan.columns:
            summary = summarize_loan_group(loan, [col]).rename(columns={col: "segment_value"})
            summary.insert(0, "section", f"{col}_summary")
            summary.insert(1, "geographic_field", col)
            frames.append(summary)
            for metric, section in [
                ("borrower_count", "top_by_borrower_count"),
                ("total_disbursed", "top_by_total_disbursed"),
                ("estimated_remaining_principal", "top_by_estimated_remaining_principal"),
                ("late_loans", "top_by_late_loans"),
                ("average_days_late", "top_by_average_days_late"),
            ]:
                top = summary.sort_values(metric, ascending=False).head(25).copy()
                top["section"] = f"{col}_{section}"
                frames.append(top)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def generate_profile_segments(loan: pd.DataFrame) -> pd.DataFrame:
    combos = [
        ["occupation_category", "gender"],
        ["occupation_category", "age_band"],
        ["district", "occupation_category"],
        ["district", "loan_type"],
        ["age_band", "loan_type"],
        ["gender", "loan_type"],
    ]
    frames = []
    for cols in combos:
        if all(col in loan.columns for col in cols):
            summary = summarize_loan_group(loan, cols)
            summary = summary[(summary["borrower_count"] >= MIN_SEGMENT_BORROWERS) & (summary["loan_count"] >= MIN_SEGMENT_LOANS)]
            summary.insert(0, "segment_definition", " by ".join(cols))
            frames.append(summary)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def generate_borrower_eda(loan: pd.DataFrame) -> pd.DataFrame:
    borrower = (
        loan.groupby("borrower_id", dropna=False)
        .agg(
            loan_count=("loan_id", "nunique"),
            total_loan_amount=("loan_amount", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "sum"),
            first_loan_date=("loan_date", "min"),
            latest_loan_date=("loan_date", "max"),
            late_loans=("late_loan_flag", "sum"),
        )
        .reset_index()
    )
    repeat_summary = pd.DataFrame(
        [
            {"section": "repeat_borrower_summary", "metric": "borrower_count", "value": borrower["borrower_id"].nunique()},
            {"section": "repeat_borrower_summary", "metric": "repeat_borrower_count", "value": int(borrower["loan_count"].gt(1).sum())},
            {"section": "repeat_borrower_summary", "metric": "repeat_borrower_rate", "value": borrower["loan_count"].gt(1).mean()},
            {"section": "repeat_borrower_summary", "metric": "average_loans_per_borrower", "value": borrower["loan_count"].mean()},
        ]
    )
    top_amount = borrower.sort_values("total_loan_amount", ascending=False).head(50).assign(section="top_borrowers_by_total_loan_amount")
    top_outstanding = borrower.sort_values("estimated_remaining_principal", ascending=False).head(50).assign(section="top_borrowers_by_estimated_remaining_principal")
    distribution = borrower["loan_count"].value_counts().sort_index().rename_axis("borrower_loan_count").reset_index(name="borrower_count")
    distribution.insert(0, "section", "borrower_loan_count_distribution")
    return pd.concat([repeat_summary, pd.DataFrame([{}]), top_amount, pd.DataFrame([{}]), top_outstanding, pd.DataFrame([{}]), distribution], ignore_index=True)


def generate_loan_distribution(cleaned: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for col in [
        "loan_amount_bucket",
        "term_bucket",
        "interest_rate_bucket",
        "principal_repayment_rate_bucket",
        "estimated_remaining_principal_bucket",
    ]:
        if col in cleaned.columns:
            dist = cleaned[["loan_id", col]].drop_duplicates()
            counts = dist[col].value_counts(dropna=False).rename_axis("bucket").reset_index(name="loan_count")
            counts.insert(0, "distribution_type", col)
            frames.append(counts)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def generate_installment_eda(cleaned: pd.DataFrame) -> pd.DataFrame:
    return (
        cleaned.groupby("payment_month_year", dropna=False)
        .agg(
            installment_rows=("loan_id", "size"),
            active_loans_with_payments=("loan_id", "nunique"),
            principal_paid=("principal_paid", "sum"),
            interest_paid=("interest_paid", "sum"),
            penalty_paid=("penalty_paid", "sum"),
            total_paid=("total_paid", "sum"),
            late_payment_rows=("late_payment_flag", "sum"),
            average_days_late=("days_late", "mean"),
        )
        .reset_index()
        .sort_values("payment_month_year")
    )


def generate_occupation_standardization(member: pd.DataFrame, loan: pd.DataFrame) -> pd.DataFrame:
    borrower_loan = (
        loan.groupby("borrower_id")
        .agg(
            loan_count=("loan_id", "nunique"),
            total_disbursed=("loan_amount", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "sum"),
        )
        .reset_index()
    )
    audit = member.merge(borrower_loan, on="borrower_id", how="left")
    audit["portfolio_borrower_id"] = audit["borrower_id"].where(audit["loan_count"].fillna(0).gt(0), pd.NA)
    return (
        audit.groupby(
            [
                "occupation_raw",
                "occupation_clean",
                "occupation_category",
                "suggested_category",
                "occupation_standardization_rule",
                "needs_occupation_review",
            ],
            dropna=False,
        )
        .agg(
            source_rows=("borrower_id", "size"),
            source_member_count=("borrower_id", "nunique"),
            borrower_count=("portfolio_borrower_id", "nunique"),
            loan_count=("loan_count", "sum"),
            total_disbursed=("total_disbursed", "sum"),
            estimated_remaining_principal=("estimated_remaining_principal", "sum"),
        )
        .reset_index()
        .sort_values(["needs_occupation_review", "borrower_count"], ascending=[False, False])
    )


def generate_member_data_quality(member: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    history_ids = set(history["borrower_id"].dropna().unique())
    member_ids = set(member["borrower_id"].dropna().unique())
    checks = [
        ("member_row_count", len(member), "info", "Rows in cleaned member table after removing blank rows and duplicate IDs."),
        ("unique_member_ids", member["borrower_id"].nunique(), "info", "Distinct borrower IDs in member file."),
        ("duplicate_member_ids", int(member["borrower_id"].duplicated().sum()), "warning", "Duplicate borrower IDs after cleaning."),
        ("missing_gender_count", int(member["gender"].isna().sum()) if "gender" in member else 0, "info", "Members missing gender."),
        ("missing_birth_year_or_age_band_count", int(member["age_band"].isna().sum()) if "age_band" in member else 0, "info", "Members missing valid birth year/age band."),
        ("missing_occupation_count", int(member["occupation_clean"].isna().sum()) if "occupation_clean" in member else 0, "warning", "Members missing occupation text."),
        ("missing_village_count", int(member["village"].isna().sum()) if "village" in member else 0, "info", "Members missing village."),
        ("missing_district_count", int(member["district"].isna().sum()) if "district" in member else 0, "info", "Members missing district."),
        ("missing_city_regency_count", int(member["city_regency"].isna().sum()) if "city_regency" in member else 0, "info", "Members missing city/regency."),
        ("unmatched_borrower_ids_in_history", len(history_ids - member_ids), "warning", "Borrower IDs in history that do not exist in member data."),
        ("member_ids_with_no_history", len(member_ids - history_ids), "info", "Member IDs with no matching loan/payment history."),
        ("occupation_values_needing_review", int(member["needs_occupation_review"].sum()) if "needs_occupation_review" in member else 0, "warning", "Member occupation values that are genuinely ambiguous, unmapped, or otherwise need manual review."),
        ("unknown_occupation_category_count", int(member["occupation_category"].eq("Other / Unknown").sum()) if "occupation_category" in member else 0, "warning", "Members categorized as Other / Unknown."),
    ]
    return pd.DataFrame(checks, columns=["quality_check", "value", "severity", "explanation"])


def compute_first_paid_off_dates(cleaned: pd.DataFrame) -> pd.DataFrame:
    rows = cleaned.sort_values(["loan_id", "payment_date", "installment_period"]).copy()
    rows["cumulative_principal_paid"] = rows.groupby("loan_id")["principal_paid"].cumsum()
    threshold = rows["loan_amount"] * 0.999999
    reached = rows[rows["cumulative_principal_paid"] >= threshold]
    return reached.groupby("loan_id")["payment_date"].min().rename("first_paid_off_date").reset_index()


def generate_balance_validation(loan: pd.DataFrame, cleaned: pd.DataFrame) -> pd.DataFrame:
    latest_data_date = cleaned["payment_date"].max()
    first_paid_off = compute_first_paid_off_dates(cleaned)
    detail = loan.merge(first_paid_off, on="loan_id", how="left")
    detail["principal_paid_gt_loan_amount"] = detail["principal_paid"] > detail["loan_amount"]
    detail["remaining_negative_before_clipping"] = detail["raw_remaining_principal_before_clipping"] < 0
    detail["installment_period_gt_term"] = detail["max_installment_period"] > detail["term_months"]
    detail["past_due_with_remaining_principal"] = (
        detail["estimated_remaining_principal"].gt(0)
        & detail["latest_due_date"].notna()
        & (detail["latest_due_date"] < latest_data_date - pd.Timedelta(days=90))
    )
    detail["zero_or_missing_loan_amount"] = detail["loan_amount"].isna() | detail["loan_amount"].le(0)
    detail["negative_principal_paid"] = detail["principal_paid"].lt(0)
    post_payoff = cleaned.merge(first_paid_off, on="loan_id", how="left")
    post_payoff["post_payoff_payment_or_penalty"] = (
        post_payoff["first_paid_off_date"].notna()
        & post_payoff["payment_date"].gt(post_payoff["first_paid_off_date"])
        & (post_payoff["total_paid"].gt(0) | post_payoff["penalty_paid"].gt(0))
    )
    paid_off_later = post_payoff.groupby("loan_id")["post_payoff_payment_or_penalty"].any().rename("paid_off_with_later_payment_or_penalty")
    detail = detail.merge(paid_off_later, on="loan_id", how="left")
    detail["paid_off_with_later_payment_or_penalty"] = detail["paid_off_with_later_payment_or_penalty"].fillna(False)

    flag_cols = [
        "principal_paid_gt_loan_amount",
        "remaining_negative_before_clipping",
        "installment_period_gt_term",
        "past_due_with_remaining_principal",
        "paid_off_with_later_payment_or_penalty",
        "zero_or_missing_loan_amount",
        "negative_principal_paid",
    ]
    detail["validation_flags"] = detail[flag_cols].apply(
        lambda row: ", ".join([col for col, value in row.items() if bool(value)]) or "none",
        axis=1,
    )
    checks = []
    explanations = {
        "principal_paid_gt_loan_amount": "Cumulative principal paid exceeds original loan amount.",
        "remaining_negative_before_clipping": "Raw remaining principal is negative before clipping to zero.",
        "installment_period_gt_term": "Observed installment period is greater than stated loan term.",
        "past_due_with_remaining_principal": "Latest due date is more than 90 days before latest payment date and principal remains outstanding.",
        "paid_off_with_later_payment_or_penalty": "Loan reached paid-off status but later payment or penalty rows exist.",
        "zero_or_missing_loan_amount": "Loan amount is zero or missing.",
        "negative_principal_paid": "Cumulative principal paid is negative.",
    }
    for col in flag_cols:
        issue_loans = detail[detail[col]]
        checks.append(
            {
                "record_type": "summary",
                "validation_check": col,
                "issue_count": len(issue_loans),
                "severity": "warning" if len(issue_loans) else "ok",
                "explanation": explanations[col],
                "loan_id_examples": ", ".join(issue_loans["loan_id"].astype(str).head(5).tolist()),
            }
        )
    summary = pd.DataFrame(checks)
    detail_out = detail[
        [
            "loan_id",
            "borrower_id",
            "loan_amount",
            "principal_paid",
            "raw_remaining_principal_before_clipping",
            "estimated_remaining_principal",
            "max_installment_period",
            "term_months",
            "latest_payment_date",
            "latest_due_date",
            "paid_off_flag",
            "validation_flags",
        ]
    ].copy()
    detail_out.insert(0, "record_type", "loan_detail")
    return pd.concat([summary, pd.DataFrame([{}]), detail_out], ignore_index=True)


def generate_data_quality_report(raw_history: pd.DataFrame, cleaned: pd.DataFrame, loan: pd.DataFrame, metadata: dict[str, Any]) -> pd.DataFrame:
    checks = [
        ("row_count", "raw_history_row_count", len(raw_history), "info", "Rows in raw history file after header detection."),
        ("row_count", "cleaned_history_row_count", len(cleaned), "info", "Rows after cleaning blank/repeated header rows."),
        ("column_count", "cleaned_column_count", len(cleaned.columns), "info", "Columns in Cleaned_Data."),
        ("duplicates", "duplicate_full_rows", int(cleaned.duplicated().sum()), "warning", "Exact duplicate cleaned rows."),
        ("dates", "invalid_loan_dates", int(cleaned["loan_date"].isna().sum()), "warning", "Rows where loan_date could not be parsed."),
        ("dates", "invalid_payment_dates", int(cleaned["payment_date"].isna().sum()), "warning", "Rows where payment_date could not be parsed."),
        ("dates", "invalid_due_dates", int(cleaned["due_date"].isna().sum()), "warning", "Rows where due_date could not be parsed."),
        ("amounts", "zero_or_negative_loan_amount_rows", int(cleaned["loan_amount"].le(0).sum()), "warning", "Rows with zero or negative loan amount."),
        ("interest", "suspicious_interest_rate_rows", int((cleaned["interest_rate_monthly"].gt(0.10) | cleaned["interest_rate_monthly"].lt(0)).sum()), "warning", "Monthly interest outside 0%-10%."),
        ("term", "suspicious_term_rows", int((cleaned["term_months"].le(0) | cleaned["term_months"].gt(60)).sum()), "warning", "Loan term outside 1-60 months."),
        ("privacy", "borrower_name_removed", "Yes", "info", "Borrower names excluded from final workbook."),
        ("enrichment", "member_match_rate", metadata.get("member_match_rate", 0), "info", "Share of installment rows matched to member data."),
        ("enrichment", "unmatched_borrower_ids_in_history", metadata.get("unmatched_borrower_ids_in_history", 0), "warning", "Borrowers in history not found in member data."),
    ]
    report = pd.DataFrame(checks, columns=["category", "check", "value", "severity", "notes"])
    missing = cleaned.isna().sum().reset_index()
    missing.columns = ["column_name", "missing_count"]
    missing["category"] = "missing_values"
    missing["check"] = "missing_by_column"
    missing["value"] = missing["missing_count"]
    missing["severity"] = np.where(missing["missing_count"].gt(0), "info", "ok")
    missing["notes"] = "Missing value count by cleaned column."
    return pd.concat([report, missing[["category", "check", "value", "severity", "notes", "column_name", "missing_count"]]], ignore_index=True)


def create_data_dictionary(cleaned: pd.DataFrame, history_mapping: pd.DataFrame, member_mapping: pd.DataFrame) -> pd.DataFrame:
    original_lookup = dict(zip(history_mapping["cleaned_column_name"], history_mapping["original_column_name"]))
    original_lookup.update(dict(zip(member_mapping["cleaned_column_name"], member_mapping["original_column_name"])))
    descriptions = {
        "borrower_id": "Anonymized borrower/member identifier.",
        "loan_id": "Loan agreement identifier.",
        "loan_date": "Loan issue/disbursement date.",
        "loan_type": "Dvs loan/product type: KF, KM, or BREG. This is not branch.",
        "loan_subtype": "Secondary loan subtype from raw Jns field.",
        "loan_amount": "Original loan amount/disbursed principal.",
        "interest_rate_monthly": "Monthly interest rate as decimal.",
        "term_months": "Loan term in months.",
        "installment_id": "Installment/payment transaction identifier.",
        "payment_date": "Payment date.",
        "due_date": "Installment due date.",
        "days_late": "Number of days late for the installment.",
        "installment_period": "Installment period number.",
        "principal_paid": "Principal amount paid on the row.",
        "interest_paid": "Interest amount paid on the row.",
        "penalty_paid": "Penalty amount paid on the row.",
        "admin_or_other_fee": "Admin or other fee amount.",
        "paid_with_deposit": "Amount paid using deposit/offset.",
        "total_paid": "Total paid on installment/payment row.",
        "collector_code": "Collector/officer code if provided.",
        "gender": "Borrower gender from member file.",
        "birth_year": "Borrower birth year; exact date of birth excluded for privacy.",
        "age_band": "Borrower age band derived from birth year.",
        "village": "Borrower village/kelurahan.",
        "district": "Borrower district/kecamatan.",
        "city_regency": "Borrower city/regency.",
        "occupation_raw": "Raw occupation text from member file.",
        "occupation_clean": "Cleaned standardized occupation text produced by script.",
        "occupation_category": "Rule-based occupation category produced by script using closest reasonable analytical category where possible.",
        "suggested_category": "Suggested analytical occupation category, especially useful for values flagged for review.",
        "occupation_standardization_rule": "Keyword rule used to categorize occupation.",
        "needs_occupation_review": "TRUE when occupation is genuinely ambiguous, unmapped, blank, or needs manual review.",
        "estimated_remaining_principal": "Original loan amount minus cumulative observed principal payments through latest available data date; derived from transaction history, not an official balance column.",
        "principal_repayment_rate": "Cumulative observed principal paid divided by original loan amount.",
        "paid_off_flag": "TRUE when estimated remaining principal is zero.",
        "borrower_loan_count": "Number of loans observed for the borrower.",
        "repeat_borrower_flag": "TRUE when borrower has more than one observed loan.",
    }
    rows = []
    for col in cleaned.columns:
        rows.append(
            {
                "cleaned_column_name": col,
                "original_column_name": original_lookup.get(col, ""),
                "data_type": str(cleaned[col].dtype),
                "description": descriptions.get(col, "Cleaned or derived analytical field."),
                "raw_or_derived": "Raw/enriched" if col in original_lookup else "Derived",
                "notes_assumptions": "PII removed or generalized where applicable." if col in {"borrower_id", "birth_year"} else "",
            }
        )
    return pd.DataFrame(rows)


def create_kpi_definitions() -> pd.DataFrame:
    wording = (
        "Estimated Remaining Principal is calculated as original loan amount minus cumulative observed principal "
        "payments through the latest available data date. Because the history file contains complete installment/payment "
        "history up to the latest export date, this is a reliable analytical estimate of unpaid principal. It is labeled "
        "estimated because it is derived from transaction history rather than pulled from an official balance column."
    )
    rows = [
        ("total_disbursed", "Total principal disbursed.", "Sum loan_amount once per loan_id.", "loan_id, loan_amount", "Yes", "Use loan-level table to avoid double-counting installment rows."),
        ("loan_count", "Number of unique loans.", "Distinct count of loan_id.", "loan_id", "Yes", ""),
        ("borrower_count", "Number of unique borrowers.", "Distinct count of borrower_id.", "borrower_id", "Yes", "Borrower names excluded for privacy."),
        ("average_loan_size", "Average disbursed loan amount.", "total_disbursed / loan_count.", "loan_amount, loan_id", "Yes", ""),
        ("repeat_borrower_rate", "Share of borrowers with more than one loan.", "repeat borrowers / total borrowers.", "borrower_id, loan_id", "Yes", ""),
        ("total_repaid", "Total observed repayments collected.", "Sum total_paid.", "total_paid", "Yes", "Includes components as recorded in the raw export."),
        ("principal_repaid", "Total observed principal repayment.", "Sum principal_paid.", "principal_paid", "Yes", ""),
        ("interest_paid", "Total observed interest repayment.", "Sum interest_paid.", "interest_paid", "Yes", ""),
        ("penalty_paid", "Total observed penalty paid.", "Sum penalty_paid.", "penalty_paid", "Yes", ""),
        ("estimated_remaining_principal", "Analytical estimate of unpaid principal.", "Sum max(loan_amount - cumulative principal_paid, 0) at loan level.", "loan_amount, principal_paid, loan_id", "Yes", wording),
        ("principal_repayment_rate", "Share of original principal repaid.", "principal_repaid / total_disbursed.", "principal_paid, loan_amount", "Yes", ""),
        ("late_payment_rate", "Share of late payment activity.", "late rows or late loans divided by relevant denominator.", "days_late", "Yes", ""),
        ("loans_with_late_payment", "Loans with at least one late payment row.", "Distinct loans where any days_late > 0.", "loan_id, days_late", "Yes", ""),
        ("loan_type_performance", "Product type performance by Dvs/loan_type.", "Group loan KPIs by loan_type.", "loan_type", "Yes", "This is not branch performance."),
        ("occupation_category_performance", "Performance by script-generated occupation category.", "Group loan KPIs by occupation_category.", "occupation_category", "Yes", "Rules generated internally; no external mapping workbook required."),
        ("demographic_segment_performance", "Performance by gender, age band, occupation category.", "Group loan KPIs by member profile fields.", "gender, age_band, occupation_category", "Yes when member fields are populated", ""),
        ("geographic_segment_performance", "Performance by village, district, city/regency.", "Group loan KPIs by geography fields.", "village, district, city_regency", "Yes when member fields are populated", ""),
    ]
    return pd.DataFrame(rows, columns=["kpi_name", "definition", "formula_logic", "required_columns", "supported_confidently", "notes_limitations"])


def create_readme(metadata: dict[str, Any], raw_history_rows: int, cleaned_rows: int) -> pd.DataFrame:
    rows = [
        ("Project", "Microfinance Cleaned EDA Workbook"),
        ("Generated at", metadata["generated_at"].strftime("%Y-%m-%d %H:%M:%S")),
        ("Script", "scripts/build_microfinance_excel_pipeline.py"),
        ("Required input 1", "input/historis.xlsx"),
        ("Required input 2", "input/data anggota jatiwangi.xlsx"),
        ("History source sheet", metadata["history_sheet_name"]),
        ("Member source sheet", metadata["member_sheet_name"]),
        ("Raw history rows", raw_history_rows),
        ("Cleaned history rows", cleaned_rows),
        ("Data grain", "One Cleaned_Data row represents one installment/payment activity record."),
        ("Occupation standardization", "Generated internally by Python keyword rules; valid occupations are mapped to the closest analytical category where possible."),
        ("Privacy", "Borrower names, phone numbers, full addresses, and exact dates of birth are excluded."),
        ("Estimated Remaining Principal wording", "Estimated Remaining Principal is calculated as original loan amount minus cumulative observed principal payments through the latest available data date. Because the history file contains complete installment/payment history up to the latest export date, this is a reliable analytical estimate of unpaid principal. It is labeled estimated because it is derived from transaction history rather than pulled from an official balance column."),
        ("Rerun command", 'python scripts/build_microfinance_excel_pipeline.py --history-file "input/historis.xlsx" --member-file "input/data anggota jatiwangi.xlsx" --output-file "output/microfinance_cleaned_eda.xlsx"'),
    ]
    return pd.DataFrame(rows, columns=["item", "detail"])


def create_assumptions() -> pd.DataFrame:
    rows = [
        ("Data grain", "One cleaned history row represents one installment/payment activity record."),
        ("Loan type", "Dvs is treated as loan_type/product type, not branch."),
        ("Loan amount", "Loan amount repeats on installment rows, so disbursement metrics use the loan-level table."),
        ("Estimated Remaining Principal", "Estimated Remaining Principal is calculated as original loan amount minus cumulative observed principal payments through the latest available data date. Because the history file contains complete installment/payment history up to the latest export date, this is a reliable analytical estimate of unpaid principal. It is labeled estimated because it is derived from transaction history rather than pulled from an official balance column."),
        ("Occupation standardization", "Occupation categories are generated internally through transparent keyword rules and review flags; valid occupations are mapped to the closest analytical category where possible."),
        ("Privacy", "Borrower name, phone, full street address, and exact date of birth are excluded from the public workbook."),
        ("No external mapping", "No occupation_category_mapping_indonesian.xlsx file is required."),
    ]
    return pd.DataFrame(rows, columns=["topic", "assumption_or_limitation"])


def create_automation_log(metadata: dict[str, Any], output_file: Path, sheet_names: list[str], cleaned_rows: int, warnings: int) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "timestamp": metadata["generated_at"].strftime("%Y-%m-%d %H:%M:%S"),
                "history_file": "historis.xlsx",
                "member_file": "data anggota jatiwangi.xlsx",
                "output_file": str(output_file),
                "sheets_generated": ", ".join(sheet_names),
                "rows_processed": cleaned_rows,
                "data_quality_warning_count": warnings,
            }
        ]
    )


def excel_safe_df(df: pd.DataFrame) -> pd.DataFrame:
    safe = df.copy()
    for col in safe.columns:
        if isinstance(safe[col].dtype, PeriodDtype):
            safe[col] = safe[col].astype(str)
        elif isinstance(safe[col].dtype, CategoricalDtype):
            safe[col] = safe[col].astype("string")
    return safe


def format_workbook(path: Path) -> None:
    wb = load_workbook(path)
    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(color="FFFFFF", bold=True)
    soft_fill = PatternFill("solid", fgColor="D9EAF7")
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        ws.sheet_view.showGridLines = False
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for col_idx in range(1, ws.max_column + 1):
            header = str(ws.cell(1, col_idx).value or "").lower()
            max_len = len(header)
            for row_idx in range(2, min(ws.max_row, 250) + 1):
                value = ws.cell(row_idx, col_idx).value
                if value is not None:
                    max_len = max(max_len, len(str(value)))
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 2, 11), 40)
            if ws.title == "Cleaned_Data" and ws.max_row > 50_000:
                continue
            if "date" in header:
                number_format = "yyyy-mm-dd"
            elif "rate" in header or "percent" in header:
                number_format = "0.0%"
            elif any(k in header for k in ["amount", "paid", "principal", "interest", "penalty", "disbursed", "remaining", "fee", "due"]):
                number_format = "#,##0"
            else:
                number_format = None
            if number_format:
                for row_idx in range(2, ws.max_row + 1):
                    ws.cell(row_idx, col_idx).number_format = number_format
        if ws.title in {"README", "Assumptions_and_Limitations", "Automation_Log"}:
            for row in ws.iter_rows():
                for cell in row:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
            ws.column_dimensions["A"].width = 32
            ws.column_dimensions["B"].width = 100
            for cell in ws[1]:
                cell.fill = soft_fill
                cell.font = Font(color="1F4E79", bold=True)
    wb.save(path)


def export_workbook(output_file: Path, sheets: dict[str, pd.DataFrame]) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_file, engine="openpyxl", datetime_format="yyyy-mm-dd", date_format="yyyy-mm-dd") as writer:
        for sheet_name, df in sheets.items():
            excel_safe_df(df).to_excel(writer, sheet_name=sheet_name, index=False)
    format_workbook(output_file)


def build_pipeline(history_file: Path, member_file: Path, output_file: Path) -> dict[str, Any]:
    validate_required_files(history_file, member_file)
    raw_history, metadata = load_history_data(history_file)
    cleaned_history, history_mapping = clean_history_data(raw_history)
    member, member_mapping, member_metadata = load_member_data(member_file)
    metadata.update(member_metadata)
    enriched, enrichment_info = enrich_history_with_members(cleaned_history, member)
    metadata.update(enrichment_info)
    loan_initial = create_loan_level_table(enriched)
    cleaned = add_derived_columns(enriched, loan_initial)
    loan = create_loan_level_table(cleaned)
    borrower_counts = loan.groupby("borrower_id")["loan_id"].nunique().rename("borrower_loan_count").reset_index()
    loan = loan.merge(borrower_counts, on="borrower_id", how="left")
    loan["repeat_borrower_flag"] = loan["borrower_loan_count"].gt(1)

    dq_report = generate_data_quality_report(raw_history, cleaned, loan, metadata)
    member_dq = generate_member_data_quality(member, cleaned_history)
    balance_validation = generate_balance_validation(loan, cleaned)
    occupation_standardization = generate_occupation_standardization(member, loan)
    data_dictionary = create_data_dictionary(cleaned, history_mapping, member_mapping)
    kpis = create_kpi_definitions()
    readme = create_readme(metadata, len(raw_history), len(cleaned))
    assumptions = create_assumptions()

    sheets = {
        "README": readme,
        "Cleaned_Data": cleaned,
        "Data_Dictionary": data_dictionary,
        "Data_Quality_Report": dq_report,
        "Member_Data_Quality": member_dq,
        "KPI_Definitions": kpis,
        "Occupation_Standardization": occupation_standardization,
        "EDA_Monthly_Trends": generate_monthly_trends(loan),
        "EDA_Loan_Type_Performance": generate_loan_type_performance(loan),
        "EDA_Occupation_Analysis": generate_occupation_analysis(loan),
        "EDA_Member_Demographics": generate_demographics(loan),
        "EDA_Geographic_Analysis": generate_geographic_analysis(loan),
        "EDA_Member_Profile_Segments": generate_profile_segments(loan),
        "EDA_Borrowers": generate_borrower_eda(loan),
        "EDA_Loan_Distribution": generate_loan_distribution(cleaned),
        "EDA_Repayment_or_Installments": generate_installment_eda(cleaned),
        "Loan_Balance_Validation": balance_validation,
        "Assumptions_and_Limitations": assumptions,
        "Automation_Log": pd.DataFrame(),
    }
    warning_count = int(dq_report["severity"].eq("warning").sum() + member_dq["severity"].eq("warning").sum())
    sheets["Automation_Log"] = create_automation_log(metadata, output_file, list(sheets.keys()), len(cleaned), warning_count)
    export_workbook(output_file, sheets)

    top_categories = (
        loan.groupby("occupation_category")["borrower_id"].nunique().sort_values(ascending=False).head(10).to_dict()
        if "occupation_category" in loan.columns
        else {}
    )
    top_geo = (
        loan.groupby("district")["loan_amount"].sum().sort_values(ascending=False).head(10).to_dict()
        if "district" in loan.columns
        else {}
    )
    result = {
        "raw_history_row_count": len(raw_history),
        "cleaned_history_row_count": len(cleaned),
        "member_row_count": len(member),
        "member_match_rate": enrichment_info["member_match_rate"],
        "unmatched_borrower_ids_in_history": enrichment_info["unmatched_borrower_ids_in_history"],
        "member_ids_with_no_history": enrichment_info["member_ids_with_no_history"],
        "unique_borrowers": loan["borrower_id"].nunique(),
        "unique_loans": loan["loan_id"].nunique(),
        "total_disbursed": float(loan["loan_amount"].sum()),
        "estimated_remaining_principal": float(loan["estimated_remaining_principal"].sum()),
        "occupation_clean_values": int(member["occupation_clean"].nunique(dropna=True)),
        "occupation_category_values": int(member["occupation_category"].nunique(dropna=True)),
        "occupations_needing_review": int(member["needs_occupation_review"].sum()),
        "top_10_occupation_categories_by_borrower_count": top_categories,
        "top_10_geographic_areas_by_total_disbursed": top_geo,
        "generated_sheet_count": len(sheets),
        "sheet_names": list(sheets.keys()),
        "errors": "None",
    }
    return result


def main() -> None:
    args = parse_args()
    result = build_pipeline(args.history_file, args.member_file, args.output_file)
    print("Microfinance Excel pipeline complete")
    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
