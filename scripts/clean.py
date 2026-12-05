from pathlib import Path
import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
RAW_PATH = BASE_DIR / 'data' / 'raw_data.csv'
CLEAN_PATH = BASE_DIR / 'data' / 'cleaned_pos_data.csv'


def deduplicate_receipts(df):
    df = df.drop_duplicates().copy()
    after_exact = len(df)
    df['Receipt_ID'] = df['Receipt_ID'].astype(str).str.strip()
    df = df.drop_duplicates(subset=['Receipt_ID'], keep='first').copy()
    after_id = len(df)
    return df, after_exact, after_id


def standardize_whitespace_and_text(df):
    text_cols = df.select_dtypes(include=['object', 'string']).columns
    for col in text_cols:
        df[col] = df[col].str.strip()

    for col in ['Shift_Name', 'Department', 'Receipt_Status']:
        df[col] = df[col].str.title()

    tender_map = {
        'cc': 'Credit Card',
        'credit card': 'Credit Card',
        'dc': 'Debit Card',
        'debit card': 'Debit Card',
        'wallet': 'Store Wallet',
        'store wallet': 'Store Wallet',
        'upi': 'UPI',
        'cash': 'Cash',
        'unknown': 'Unknown',
    }
    df['Tender_Type'] = df['Tender_Type'].fillna('Unknown').str.strip().str.lower()
    df['Tender_Type'] = df['Tender_Type'].replace(tender_map)
    return df


def normalize_store_cities(df):
    city_map = {
        'mumbai': 'Mumbai',
        'mumabi': 'Mumbai',
        'pune': 'Pune',
        'bengaluru': 'Bengaluru',
        'bangalore': 'Bengaluru',
        'delhi': 'Delhi',
        'new delhi': 'Delhi',
        'hyderabad': 'Hyderabad',
        'hyd': 'Hyderabad',
    }
    df['Store_City'] = df['Store_City'].str.strip().str.lower().map(city_map)
    return df


def parse_transaction_dates(df):
    df['Txn_Date'] = pd.to_datetime(
        df['Txn_Date'], format='mixed', dayfirst=True, errors='coerce'
    )
    df = df.dropna(subset=['Txn_Date']).copy()
    return df, len(df)


def sanitize_numeric_strings(df):
    df['Units_Sold'] = df['Units_Sold'].astype(str).str.strip().str.lower()
    df['Units_Sold'] = df['Units_Sold'].replace({'two': '2', 'three': '3'})
    df['Units_Sold'] = pd.to_numeric(df['Units_Sold'], errors='coerce')

    df['Unit_Price'] = df['Unit_Price'].astype(str).str.replace('$', '', regex=False)
    df['Unit_Price'] = df['Unit_Price'].str.replace(',', '', regex=False).str.strip()
    df['Unit_Price'] = pd.to_numeric(df['Unit_Price'], errors='coerce')

    df['Checkout_Seconds'] = df['Checkout_Seconds'].astype(str).str.replace(' sec', '', case=False, regex=False).str.strip()
    df['Checkout_Seconds'] = pd.to_numeric(df['Checkout_Seconds'], errors='coerce')
    return df


def clean_promo_value(val):
    if pd.isna(val):
        return 0.0
    text = str(val).strip()
    if text == '':
        return 0.0
    if text.endswith('%'):
        num = float(text[:-1].strip()) / 100.0
    else:
        num = float(text)
        if num >= 1.0:
            num = num / 100.0
    if num < 0.0 or num > 0.80:
        return 0.0
    return round(num, 4)


def normalize_promo_discounts(df):
    df['Promo_Discount'] = df['Promo_Discount'].apply(clean_promo_value)
    return df


def apply_domain_imputation(df):
    region_map = {
        'Mumbai': 'West',
        'Pune': 'West',
        'Bengaluru': 'South',
        'Hyderabad': 'South',
        'Delhi': 'North',
    }
    df['Store_Region'] = df['Store_Region'].fillna(df['Store_City'].map(region_map))
    df['Register_ID'] = df['Register_ID'].fillna('MOBILE-POS')
    df['Shift_Name'] = df['Shift_Name'].fillna('Afternoon')

    df.loc[df['Unit_Price'] <= 0, 'Unit_Price'] = np.nan
    sku_medians = df.groupby('Item_SKU')['Unit_Price'].median()
    df['Unit_Price'] = df['Unit_Price'].fillna(df['Item_SKU'].map(sku_medians)).round(2)
    return df


def filter_units_and_checkout_outliers(df):
    df = df[(df['Units_Sold'] > 0) & (df['Units_Sold'] <= 100)].copy()
    df['Units_Sold'] = df['Units_Sold'].astype(int)

    df.loc[df['Checkout_Seconds'] < 0, 'Checkout_Seconds'] = np.nan
    median_seconds = int(round(df['Checkout_Seconds'].median()))
    df['Checkout_Seconds'] = df['Checkout_Seconds'].fillna(median_seconds).astype(int)
    return df, len(df)


def validate_and_impute_ratings(df):
    df.loc[(df['Cashier_Rating'] < 1.0) | (df['Cashier_Rating'] > 5.0), 'Cashier_Rating'] = np.nan
    dept_medians = df.groupby('Department')['Cashier_Rating'].median()
    df['Cashier_Rating'] = df['Cashier_Rating'].fillna(df['Department'].map(dept_medians)).round(1)
    return df


def engineer_features_and_export(df, initial_rows, after_exact, after_id, after_date, after_units):
    df['Gross_Sales'] = (df['Units_Sold'] * df['Unit_Price']).round(2)
    df['Net_Sales'] = (df['Gross_Sales'] * (1.0 - df['Promo_Discount'])).round(2)
    df['Txn_Month'] = df['Txn_Date'].dt.strftime('%Y-%m')
    df['Txn_DayOfWeek'] = df['Txn_Date'].dt.day_name()

    remaining_nulls = int(df.isna().sum().sum())
    assert remaining_nulls == 0, f'Expected 0 nulls, found {remaining_nulls}'

    df = df.sort_values(['Txn_Date', 'Receipt_ID']).reset_index(drop=True)
    df.to_csv(CLEAN_PATH, index=False)

    print('=== City Pulse POS — Data Cleaning Row Audit Summary ===')
    print(f'Initial raw rows               : {initial_rows}')
    print(f'After exact deduplication      : {after_exact} (removed {initial_rows - after_exact})')
    print(f'After Receipt_ID deduplication : {after_id} (removed {after_exact - after_id})')
    print(f'After invalid Txn_Date removal : {after_date} (removed {after_id - after_date})')
    print(f'After Units_Sold filtering     : {after_units} (removed {after_date - after_units})')
    print(f'Total rows removed             : {initial_rows - after_units}')
    print(f'Remaining null cells           : {remaining_nulls}')
    print(f'Exported cleaned dataset to    : {CLEAN_PATH}')
    return df


def main():
    df = pd.read_csv(RAW_PATH)
    initial_rows = len(df)

    df, after_exact, after_id = deduplicate_receipts(df)
    df = standardize_whitespace_and_text(df)
    df = normalize_store_cities(df)
    df, after_date = parse_transaction_dates(df)
    df = sanitize_numeric_strings(df)
    df = normalize_promo_discounts(df)
    df = apply_domain_imputation(df)
    df, after_units = filter_units_and_checkout_outliers(df)
    df = validate_and_impute_ratings(df)
    engineer_features_and_export(df, initial_rows, after_exact, after_id, after_date, after_units)


if __name__ == '__main__':
    main()