from pathlib import Path
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
RAW_FILE = DATA_DIR / "raw_data.csv"
CLEAN_FILE = DATA_DIR / "cleaned_pos_data.csv"


CITY_NAMES = {
    "mumbai": "Mumbai",
    "mumabi": "Mumbai",
    "pune": "Pune",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CITY_REGIONS = {
    "Mumbai": "West",
    "Pune": "West",
    "Bengaluru": "South",
    "Hyderabad": "South",
    "Delhi": "North",
}

TENDER_NAMES = {
    "cc": "Credit Card",
    "credit card": "Credit Card",
    "dc": "Debit Card",
    "debit card": "Debit Card",
    "wallet": "Store Wallet",
    "store wallet": "Store Wallet",
    "upi": "UPI",
    "cash": "Cash",
}




def standardize_text(data):
    for column in data.columns:
        if data[column].dtype == "object":
            data[column] = data[column].str.strip()
    return data


def normalize_promo(value):
    if pd.isna(value):
        return 0.0
    text = str(value).strip()
    has_percent = text.endswith("%")
    if has_percent:
        text = text[:-1].strip()
    number = pd.to_numeric(text, errors="coerce")
    if pd.isna(number):
        return 0.0
    if has_percent or number > 1:
        number = number / 100
    if number < 0 or number > 0.80:
        return 0.0
    return float(number)


def parse_dates(series):
    return pd.to_datetime(series, format="mixed", dayfirst=True, errors="coerce")


def clean_data(data):
    audit = {}
    audit["Original rows"] = len(data)

    data = data.drop_duplicates().copy()
    audit["After exact duplicate removal"] = len(data)
    data = standardize_text(data)

    data["Store_City"] = data["Store_City"].fillna("").str.strip().str.lower().map(CITY_NAMES)
    data["Store_City"] = data["Store_City"].fillna("Unknown")

    data["Shift_Name"] = data["Shift_Name"].fillna("").str.strip().str.title()
    data["Shift_Name"] = data["Shift_Name"].replace("", "Afternoon")

    for column in ["Department", "Receipt_Status"]:
        data[column] = data[column].fillna("").str.strip().str.title()
        data[column] = data[column].replace("", "Unknown")

    data["Register_ID"] = data["Register_ID"].fillna("").str.strip().str.upper()
    data["Register_ID"] = data["Register_ID"].replace("", "MOBILE-POS")

    tender_values = data["Tender_Type"].fillna("").str.strip().str.lower()
    data["Tender_Type"] = tender_values.map(TENDER_NAMES).fillna("Unknown")

    data["Store_Region"] = data["Store_Region"].fillna("").str.strip().str.title()
    missing_region = data["Store_Region"].eq("")
    data.loc[missing_region, "Store_Region"] = data.loc[missing_region, "Store_City"].map(CITY_REGIONS)
    data["Store_Region"] = data["Store_Region"].fillna("Unknown")

    data["Txn_Date"] = parse_dates(data["Txn_Date"])
    invalid_dates = data["Txn_Date"].isna()
    audit["Rows dropped for invalid or missing dates"] = int(invalid_dates.sum())
    data = data.loc[~invalid_dates].copy()

    unit_values = data["Units_Sold"].fillna("").str.strip().str.lower()
    unit_values = unit_values.replace({"two": "2", "three": "3"})
    data["Units_Sold"] = pd.to_numeric(unit_values, errors="coerce")
    invalid_units = data["Units_Sold"].isna() | (data["Units_Sold"] <= 0) | (data["Units_Sold"] > 100)
    audit["Rows dropped for invalid units sold"] = int(invalid_units.sum())
    data = data.loc[~invalid_units].copy()

    duplicate_receipts = data["Receipt_ID"].duplicated(keep="first")
    audit["Duplicate receipt IDs removed after validity checks"] = int(duplicate_receipts.sum())
    data = data.loc[~duplicate_receipts].copy()

    price_values = data["Unit_Price"].fillna("").str.replace("$", "", regex=False).str.replace(",", "", regex=False).str.strip()
    data["Unit_Price"] = pd.to_numeric(price_values, errors="coerce")
    data.loc[data["Unit_Price"] <= 0, "Unit_Price"] = float("nan")
    sku_medians = data.groupby("Item_SKU")["Unit_Price"].median()
    data["Unit_Price"] = data["Unit_Price"].fillna(data["Item_SKU"].map(sku_medians))
    if data["Unit_Price"].isna().any():
        overall_price_median = data["Unit_Price"].median()
        data["Unit_Price"] = data["Unit_Price"].fillna(overall_price_median)

    data["Promo_Discount"] = data["Promo_Discount"].apply(normalize_promo)

    data["Checkout_Seconds"] = data["Checkout_Seconds"].fillna("").str.replace(r"(?i)\s*sec$", "", regex=True).str.strip()
    data["Checkout_Seconds"] = pd.to_numeric(data["Checkout_Seconds"], errors="coerce")
    data.loc[data["Checkout_Seconds"] < 0, "Checkout_Seconds"] = float("nan")
    checkout_median = data["Checkout_Seconds"].median()
    data["Checkout_Seconds"] = data["Checkout_Seconds"].fillna(checkout_median).round().astype(int)

    data["Cashier_Rating"] = pd.to_numeric(data["Cashier_Rating"], errors="coerce")
    invalid_ratings = (data["Cashier_Rating"] < 1.0) | (data["Cashier_Rating"] > 5.0)
    data.loc[invalid_ratings, "Cashier_Rating"] = float("nan")
    department_medians = data.groupby("Department")["Cashier_Rating"].median()
    data["Cashier_Rating"] = data["Cashier_Rating"].fillna(data["Department"].map(department_medians))
    if data["Cashier_Rating"].isna().any():
        data["Cashier_Rating"] = data["Cashier_Rating"].fillna(data["Cashier_Rating"].median())
    data["Cashier_Rating"] = data["Cashier_Rating"].round(1)

    data["Units_Sold"] = data["Units_Sold"].astype(int)
    data["Gross_Sales"] = data["Units_Sold"] * data["Unit_Price"]
    data["Net_Sales"] = data["Gross_Sales"] * (1 - data["Promo_Discount"])
    data["Txn_Month"] = data["Txn_Date"].dt.strftime("%Y-%m")
    data["Txn_DayOfWeek"] = data["Txn_Date"].dt.day_name()

    data = data.reset_index(drop=True)
    audit["Final cleaned rows"] = len(data)
    audit["Final unique receipt IDs"] = int(data["Receipt_ID"].nunique())
    audit["Remaining null cells"] = int(data.isna().sum().sum())

    if audit["Remaining null cells"] != 0:
        missing = data.isna().sum()
        raise ValueError(f"Cleaning left missing values:\n{missing[missing > 0]}")

    if data["Receipt_ID"].duplicated().any():
        raise ValueError("Duplicate Receipt_ID values remain after cleaning.")

    return data, audit


def main():
    if not RAW_FILE.exists():
        raise FileNotFoundError(f"Raw dataset not found: {RAW_FILE}")

    raw_data = pd.read_csv(RAW_FILE, dtype=str)
    required_columns = [
        "Receipt_ID", "Txn_Date", "Store_City", "Store_Region", "Register_ID",
        "Shift_Name", "Department", "Item_SKU", "Units_Sold", "Unit_Price",
        "Promo_Discount", "Tender_Type", "Receipt_Status", "Cashier_Rating",
        "Checkout_Seconds",
    ]
    missing_columns = [column for column in required_columns if column not in raw_data.columns]
    if missing_columns:
        raise ValueError(f"The raw dataset is missing required columns: {missing_columns}")

    cleaned_data, audit = clean_data(raw_data)
    CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    cleaned_data.to_csv(CLEAN_FILE, index=False, date_format="%Y-%m-%d")

    print("CITY PULSE POS - DATA CLEANING AUDIT")
    print("=" * 46)
    for label, value in audit.items():
        print(f"{label:<48} {value:>8}")
    print("=" * 46)
    print(f"Cleaned dataset saved to: {CLEAN_FILE}")
    print("Data quality check passed: no null cells and no duplicate receipt IDs.")


if __name__ == "__main__":
    main()
