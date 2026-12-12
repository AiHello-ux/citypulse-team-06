"""Silver layer: enrich bronze POS receipts with analysis-ready features.

Reads ``data/bronze_data.csv`` (or ``--input``) and writes
``data/silver_data.csv``. Implements the 7 Silver enrichment objectives:
sales features, calendar features, promo tier, checkout-speed bucket,
mobile-POS flag, sales-loss feature, and a verified enriched export.
"""

import argparse
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

MONETARY_COLUMNS = ["Unit_Price", "Gross_Sales", "Net_Sales", "Promo_Amount", "Sales_Lost"]


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else BASE_DIR / p


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Silver layer: enrich bronze POS data.")
    parser.add_argument("--input", default="data/bronze_data.csv",
                        help="Bronze input CSV (default: data/bronze_data.csv).")
    parser.add_argument("--output", default="data/silver_data.csv",
                        help="Silver output CSV (default: data/silver_data.csv).")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path = resolve(args.input)
    output_path = resolve(args.output)

    df = pd.read_csv(input_path, parse_dates=["Txn_Date"])
    print(f"Loaded bronze data: {input_path}  shape={df.shape}")

    # 1. Sales features.
    df["Gross_Sales"] = (df["Units_Sold"] * df["Unit_Price"]).round(2)
    df["Net_Sales"] = (df["Gross_Sales"] * (1.0 - df["Promo_Discount"])).round(2)
    df["Promo_Amount"] = (df["Gross_Sales"] - df["Net_Sales"]).round(2)

    # 2. Calendar features.
    df["Txn_Month"] = df["Txn_Date"].dt.strftime("%Y-%m")
    df["Txn_DayOfWeek"] = df["Txn_Date"].dt.day_name()
    df["Is_Weekend"] = df["Txn_DayOfWeek"].isin(["Saturday", "Sunday"])

    # 3. Promo tier feature.
    df["Promo_Tier"] = pd.cut(
        df["Promo_Discount"],
        bins=[-0.001, 0.0, 0.10, 0.20, float("inf")],
        labels=["0% (Full Price)", "1%–10% (Low)", "11%–20% (Medium)", ">20% (Deep)"],
    ).astype(str)

    # 4. Checkout speed feature.
    df["Checkout_Speed_Bucket"] = pd.cut(
        df["Checkout_Seconds"],
        bins=[-1, 30, 60, 120, float("inf")],
        labels=["<=30s", "31-60s", "61-120s", ">120s"],
    ).astype(str)

    # 5. Terminal flag.
    df["Is_Mobile_POS"] = df["Register_ID"] == "MOBILE-POS"

    # 6. Sales-loss feature (gross value of refunded/voided receipts).
    df["Sales_Lost"] = df["Gross_Sales"].where(
        df["Receipt_Status"].isin(["Refunded", "Voided"]), 0.0)

    # 7. Verification & enriched export.
    for col in MONETARY_COLUMNS:
        df[col] = df[col].round(2)
    remaining_nulls = int(df.isna().sum().sum())
    assert remaining_nulls == 0, f"Expected 0 nulls in silver data, found {remaining_nulls}"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)

    print(f"Remaining null cells: {remaining_nulls}")
    print(f"Final silver shape: {df.shape}")
    print(f"Columns: {list(df.columns)}")
    print(f"Exported silver dataset: {output_path}")


if __name__ == "__main__":
    main()
