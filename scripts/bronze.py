"""Bronze layer: clean raw City Pulse POS receipts.

Reads ``data/raw_data.csv`` (or ``--input``) and writes ``data/bronze_data.csv``.
Implements the 10 Bronze cleaning objectives from the v2 capstone brief:
exact-duplicate removal, text standardisation, city normalisation,
multi-format date parsing, numeric sanitisation, promo normalisation,
domain-driven imputation, unit/checkout outlier filtering, cashier-rating
validation, and a verified clean export.

Duplicate ``Receipt_ID`` values are resolved after the invalid-date and
invalid-unit checks, keeping the first *valid* receipt in source order, so an
invalid first occurrence cannot shadow a later valid copy of the same receipt.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

REQUIRED_COLUMNS = [
    "Receipt_ID", "Txn_Date", "Store_City", "Store_Region", "Register_ID",
    "Shift_Name", "Department", "Item_SKU", "Units_Sold", "Unit_Price",
    "Promo_Discount", "Tender_Type", "Receipt_Status", "Cashier_Rating",
    "Checkout_Seconds",
]

CITY_MAP = {
    "mumbai": "Mumbai", "mumabi": "Mumbai",
    "pune": "Pune",
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
    "delhi": "Delhi", "new delhi": "Delhi",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}

REGION_MAP = {
    "Mumbai": "West", "Pune": "West",
    "Bengaluru": "South", "Hyderabad": "South",
    "Delhi": "North",
}

TENDER_MAP = {
    "cc": "Credit Card", "credit card": "Credit Card",
    "dc": "Debit Card", "debit card": "Debit Card",
    "wallet": "Store Wallet", "store wallet": "Store Wallet",
    "upi": "UPI", "cash": "Cash", "unknown": "Unknown",
}


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else BASE_DIR / p


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bronze layer: clean raw POS receipts.")
    parser.add_argument("--input", default="data/raw_data.csv",
                        help="Raw input CSV (default: data/raw_data.csv).")
    parser.add_argument("--output", default="data/bronze_data.csv",
                        help="Bronze output CSV (default: data/bronze_data.csv).")
    return parser.parse_args()


def clean_promo_value(val) -> float:
    """Normalise one Promo_Discount value to a decimal in [0, 0.80]."""
    if pd.isna(val):
        return 0.0
    text = str(val).strip()
    if text == "":
        return 0.0
    try:
        if text.endswith("%"):
            num = float(text[:-1].strip()) / 100.0
        else:
            num = float(text)
            if num >= 1.0:  # whole-number percentage, e.g. 10 -> 0.10
                num = num / 100.0
    except ValueError:
        return 0.0
    if num < 0.0 or num > 0.80:
        return 0.0
    return round(num, 4)


def main() -> None:
    args = parse_args()
    input_path = resolve(args.input)
    output_path = resolve(args.output)
    audit = []

    df = pd.read_csv(input_path)
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    df = df[REQUIRED_COLUMNS].copy()
    audit.append(("Raw rows loaded", len(df)))

    # 1a. Exact duplicate rows; strip Receipt_ID for later matching.
    df = df.drop_duplicates().copy()
    df["Receipt_ID"] = df["Receipt_ID"].astype(str).str.strip()
    audit.append(("After exact-duplicate removal", len(df)))

    # 2. Whitespace & text standardisation.
    text_cols = df.select_dtypes(include=["object", "string"]).columns
    for col in text_cols:
        df[col] = df[col].str.strip()
    for col in ["Shift_Name", "Department", "Receipt_Status"]:
        df[col] = df[col].str.title()  # 'WEEKEND-PEAK' -> 'Weekend-Peak'
    tender = df["Tender_Type"].fillna("Unknown").str.lower()
    df["Tender_Type"] = tender.map(TENDER_MAP).fillna("Unknown")
    # Whitespace-only cells became '' above; treat them as missing.
    for col in ["Store_Region", "Register_ID", "Shift_Name"]:
        df[col] = df[col].replace("", np.nan)

    # 3. Store city normalisation.
    df["Store_City"] = df["Store_City"].str.lower().map(CITY_MAP)

    # 4. Multi-format date parsing; drop null/invalid dates (NaT).
    df["Txn_Date"] = pd.to_datetime(df["Txn_Date"], format="mixed",
                                    dayfirst=True, errors="coerce")
    df = df.dropna(subset=["Txn_Date"]).copy()
    audit.append(("After invalid Txn_Date removal", len(df)))

    # 5. Numeric string sanitisation.
    units_text = df["Units_Sold"].astype(str).str.strip().str.lower()
    units_text = units_text.replace({"two": "2", "three": "3"})
    df["Units_Sold"] = pd.to_numeric(units_text, errors="coerce")

    price_text = df["Unit_Price"].astype(str).str.replace("$", "", regex=False)
    df["Unit_Price"] = pd.to_numeric(
        price_text.str.replace(",", "", regex=False).str.strip(), errors="coerce")

    checkout_text = df["Checkout_Seconds"].astype(str).str.replace(
        " sec", "", case=False, regex=False)
    df["Checkout_Seconds"] = pd.to_numeric(checkout_text.str.strip(), errors="coerce")

    # 6. Promo discount normalisation (audit how many were reset to 0).
    raw_promo_count_invalid = int(
        ((df["Promo_Discount"].isna()) |
         ((df["Promo_Discount"].apply(clean_promo_value) == 0.0) &
          (df["Promo_Discount"].fillna("").astype(str).str.strip()
           .replace({"0": "x", "0.0": "x", "0%": "x"}, regex=False) != "x"))).sum())
    df["Promo_Discount"] = df["Promo_Discount"].apply(clean_promo_value)
    audit.append((f"Promo values reset/filled to 0.0 ({raw_promo_count_invalid} rows)", len(df)))

    # 7. Domain-driven imputation.
    df["Store_Region"] = df["Store_Region"].fillna(df["Store_City"].map(REGION_MAP))
    df["Register_ID"] = df["Register_ID"].fillna("MOBILE-POS")
    df["Shift_Name"] = df["Shift_Name"].fillna("Afternoon")
    df.loc[df["Unit_Price"] <= 0, "Unit_Price"] = np.nan
    sku_medians = df.groupby("Item_SKU")["Unit_Price"].median()
    global_price_median = df["Unit_Price"].median()
    df["Unit_Price"] = df["Unit_Price"].fillna(df["Item_SKU"].map(sku_medians))
    df["Unit_Price"] = df["Unit_Price"].fillna(global_price_median).round(2)

    # 8. Units & checkout-duration outlier filtering.
    df = df.dropna(subset=["Units_Sold"]).copy()
    df = df[(df["Units_Sold"] > 0) & (df["Units_Sold"] <= 100)].copy()
    df["Units_Sold"] = df["Units_Sold"].astype(int)
    audit.append(("After Units_Sold filtering (1-100)", len(df)))

    negative_checkout = int((df["Checkout_Seconds"] < 0).sum())
    df.loc[df["Checkout_Seconds"] < 0, "Checkout_Seconds"] = np.nan
    median_seconds = int(round(df["Checkout_Seconds"].median()))
    df["Checkout_Seconds"] = df["Checkout_Seconds"].fillna(median_seconds).astype(int)
    audit.append((f"Negative Checkout_Seconds imputed ({negative_checkout} rows)", len(df)))

    # 9. Cashier rating validation & department-median imputation.
    invalid_rating = int(((df["Cashier_Rating"] < 1.0) |
                          (df["Cashier_Rating"] > 5.0)).sum())
    df.loc[(df["Cashier_Rating"] < 1.0) | (df["Cashier_Rating"] > 5.0),
           "Cashier_Rating"] = np.nan
    dept_medians = df.groupby("Department")["Cashier_Rating"].median()
    global_rating_median = df["Cashier_Rating"].median()
    df["Cashier_Rating"] = df["Cashier_Rating"].fillna(df["Department"].map(dept_medians))
    df["Cashier_Rating"] = df["Cashier_Rating"].fillna(global_rating_median).round(1)
    audit.append((f"Invalid Cashier_Rating imputed ({invalid_rating} rows)", len(df)))

    # 1b. Resolve duplicate Receipt_IDs, keeping the first valid receipt.
    df = df.drop_duplicates(subset=["Receipt_ID"], keep="first").copy()
    audit.append(("After duplicate Receipt_ID resolution", len(df)))

    # 10. Verification & clean export.
    df = df.sort_values(["Txn_Date", "Receipt_ID"]).reset_index(drop=True)
    remaining_nulls = int(df.isna().sum().sum())
    assert remaining_nulls == 0, f"Expected 0 nulls in bronze data, found {remaining_nulls}"
    assert df["Receipt_ID"].is_unique, "Duplicate Receipt_ID values remain in bronze data"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    print("=== Bronze Layer Row Audit ===")
    prev = None
    for label, count in audit:
        removed = "" if prev is None else f"  (removed {prev - count})"
        print(f"{label:<55} {count:>8,}{removed}")
        prev = count
    print(f"Remaining null cells: {remaining_nulls}")
    print(f"Exported bronze dataset: {output_path}  shape={df.shape}")


if __name__ == "__main__":
    main()
