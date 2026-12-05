from pathlib import Path
import argparse
import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
CLEAN_FILE = DATA_DIR / "cleaned_pos_data.csv"
SUMMARY_FILE = DATA_DIR / "pos_kpi_summary.csv"


CITY_NAMES = {
    "mumbai": "Mumbai",
    "pune": "Pune",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
    "all": "ALL",
}

CITY_ORDER = ["Mumbai", "Pune", "Bengaluru", "Delhi", "Hyderabad"]
SHIFT_ORDER = ["Morning", "Afternoon", "Evening", "Weekend-Peak"]
DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
REGISTER_ORDER = [f"POS-{number:02d}" for number in range(1, 9)] + ["MOBILE-POS"]
STATUS_ORDER = ["Settled", "Refunded", "Voided", "Hold"]
PROMO_ORDER = ["0% (Full Price)", "1%-10% (Low)", "11%-20% (Medium)", ">20% (Deep)"]


class KPICollector:
    def __init__(self):
        self.rows = []

    def add(self, analysis, metric, dimension="Overall", category="All", value=np.nan):
        self.rows.append({
            "Analysis": analysis,
            "Metric": metric,
            "Dimension": dimension,
            "Category": category,
            "Value": value,
        })

    def add_table(self, analysis, metric_columns, table, dimension_column=None, category_column=None):
        for _, row in table.iterrows():
            dimension = row[dimension_column] if dimension_column and dimension_column in table.columns else "Overall"
            category = row[category_column] if category_column and category_column in table.columns else "All"
            for column in metric_columns:
                self.add(analysis, column, dimension, category, row[column])

    def to_frame(self):
        return pd.DataFrame(self.rows, columns=["Analysis", "Metric", "Dimension", "Category", "Value"])


def print_section(title, table):
    print("\n" + title)
    print("-" * len(title))
    if isinstance(table, pd.DataFrame):
        if table.empty:
            print("No records available for this section.")
        else:
            print(table.to_string(index=False, float_format=lambda value: f"{value:,.2f}"))
    else:
        print(table)


def money(value):
    return float(value) if pd.notna(value) else 0.0


def run_analysis(data, city_filter):
    collector = KPICollector()
    selected = data.copy()

    if city_filter != "ALL":
        selected = selected.loc[selected["Store_City"] == city_filter].copy()

    if selected.empty:
        raise ValueError(f"No cleaned records found for city: {city_filter}")

    settled = selected.loc[selected["Receipt_Status"] == "Settled"].copy()
    city_label = city_filter
    print(f"CITY PULSE POS - STORE ANALYTICS | CITY: {city_label}")
    print("=" * 72)
    print(f"Cleaned receipts in scope: {len(selected):,}")
    print(f"Settled receipts in scope: {len(settled):,}")

    total_settled = int(len(settled))
    total_units = int(settled["Units_Sold"].sum())
    gross_sales = money(settled["Gross_Sales"].sum())
    net_sales = money(settled["Net_Sales"].sum())
    promo_discount = gross_sales - net_sales
    average_basket_value = net_sales / total_settled if total_settled else 0.0

    executive_kpis = pd.DataFrame([
        {"KPI": "Total Settled Receipts", "Value": total_settled},
        {"KPI": "Total Units Sold", "Value": total_units},
        {"KPI": "Gross Sales", "Value": gross_sales},
        {"KPI": "Total Promo Discount", "Value": promo_discount},
        {"KPI": "Net Sales", "Value": net_sales},
        {"KPI": "Average Basket Value (ABV)", "Value": average_basket_value},
    ])
    print_section("1. EXECUTIVE POS TOPLINE KPIs", executive_kpis)
    for _, row in executive_kpis.iterrows():
        collector.add("Executive POS Topline KPIs", row["KPI"], "Overall", city_label, row["Value"])

    city_table = settled.groupby(["Store_Region", "Store_City"], as_index=False).agg(
        Receipt_Count=("Receipt_ID", "count"),
        Net_Sales=("Net_Sales", "sum"),
    )
    if not city_table.empty:
        city_table["ABV"] = city_table["Net_Sales"] / city_table["Receipt_Count"]
        chain_sales = city_table["Net_Sales"].sum()
        city_table["Sales_Share_Pct"] = np.where(
            chain_sales != 0,
            city_table["Net_Sales"] / chain_sales * 100,
            0.0,
        )
        city_table = city_table.sort_values("Net_Sales", ascending=False).reset_index(drop=True)
    print_section("2. CITY AND REGION SALES LEADERBOARD", city_table)
    if not city_table.empty:
        collector.add_table(
            "City and Region Sales Leaderboard",
            ["Receipt_Count", "Net_Sales", "ABV", "Sales_Share_Pct"],
            city_table,
            "Store_Region",
            "Store_City",
        )

    department_table = settled.groupby("Department", as_index=False).agg(
        Net_Sales=("Net_Sales", "sum"),
        Units_Sold=("Units_Sold", "sum"),
        Average_Promo_Discount_Pct=("Promo_Discount", "mean"),
    )
    department_table["Average_Promo_Discount_Pct"] = department_table["Average_Promo_Discount_Pct"] * 100
    department_table = department_table.sort_values("Net_Sales", ascending=False)
    print_section("3A. DEPARTMENT PERFORMANCE", department_table)
    if not department_table.empty:
        collector.add_table(
            "Department Performance",
            ["Net_Sales", "Units_Sold", "Average_Promo_Discount_Pct"],
            department_table,
            "Department",
            "Department",
        )

    sku_table = settled.groupby("Item_SKU", as_index=False).agg(
        Net_Sales=("Net_Sales", "sum"),
        Units_Sold=("Units_Sold", "sum"),
    )
    sku_table = sku_table.sort_values("Net_Sales", ascending=False).head(5).reset_index(drop=True)
    print_section("3B. TOP 5 SKUs BY NET SALES", sku_table)
    if not sku_table.empty:
        collector.add_table("Top 5 SKU Performance", ["Net_Sales", "Units_Sold"], sku_table, "Item_SKU", "Item_SKU")

    months = [f"2025-{month:02d}" for month in range(1, 13)]
    monthly_table = settled.groupby("Txn_Month").agg(
        Net_Sales=("Net_Sales", "sum"),
        Receipt_Count=("Receipt_ID", "count"),
    ).reindex(months, fill_value=0).reset_index(names="Txn_Month")
    monthly_table["MoM_Growth_Pct"] = monthly_table["Net_Sales"].pct_change(fill_method=None) * 100
    print_section("4. MONTHLY POS SALES TREND AND MOM GROWTH", monthly_table)
    collector.add_table("Monthly POS Sales Trend", ["Net_Sales", "Receipt_Count", "MoM_Growth_Pct"], monthly_table, "Txn_Month", "Txn_Month")

    day_table = settled.groupby("Txn_DayOfWeek").agg(
        Net_Sales=("Net_Sales", "sum"),
        Receipt_Count=("Receipt_ID", "count"),
    ).reindex(DAY_ORDER, fill_value=0).reset_index(names="Txn_DayOfWeek")
    day_table["ABV"] = np.where(day_table["Receipt_Count"] > 0, day_table["Net_Sales"] / day_table["Receipt_Count"], 0.0)
    print_section("5A. DAY-OF-WEEK PERFORMANCE", day_table)
    collector.add_table("Day of Week Performance", ["Net_Sales", "Receipt_Count", "ABV"], day_table, "Txn_DayOfWeek", "Txn_DayOfWeek")

    shift_table = settled.groupby("Shift_Name").agg(
        Net_Sales=("Net_Sales", "sum"),
        Receipt_Count=("Receipt_ID", "count"),
    ).reindex(SHIFT_ORDER, fill_value=0).reset_index(names="Shift_Name")
    shift_table["ABV"] = np.where(shift_table["Receipt_Count"] > 0, shift_table["Net_Sales"] / shift_table["Receipt_Count"], 0.0)
    print_section("5B. SHIFT PERFORMANCE", shift_table)
    collector.add_table("Shift Performance", ["Net_Sales", "Receipt_Count", "ABV"], shift_table, "Shift_Name", "Shift_Name")

    register_table = settled.groupby("Register_ID").agg(
        Settled_Receipts=("Receipt_ID", "count"),
        Net_Sales=("Net_Sales", "sum"),
        Median_Checkout_Seconds=("Checkout_Seconds", "median"),
    ).reindex(REGISTER_ORDER)
    register_table["Settled_Receipts"] = register_table["Settled_Receipts"].fillna(0).astype(int)
    register_table["Net_Sales"] = register_table["Net_Sales"].fillna(0.0)
    register_table = register_table.reset_index(names="Register_ID")
    print_section("6. REGISTER UTILIZATION AND TERMINAL THROUGHPUT", register_table)
    collector.add_table(
        "Register Utilization",
        ["Settled_Receipts", "Net_Sales", "Median_Checkout_Seconds"],
        register_table,
        "Register_ID",
        "Register_ID",
    )

    status_counts = selected["Receipt_Status"].value_counts().reindex(STATUS_ORDER, fill_value=0)
    status_table = pd.DataFrame({
        "Receipt_Status": STATUS_ORDER,
        "Receipt_Count": status_counts.values,
        "Share_Pct": status_counts.values / len(selected) * 100,
    })
    print_section("7A. RECEIPT STATUS BREAKDOWN", status_table)
    collector.add_table("Receipt Status Breakdown", ["Receipt_Count", "Share_Pct"], status_table, "Receipt_Status", "Receipt_Status")

    department_status_counts = pd.crosstab(selected["Department"], selected["Receipt_Status"])
    department_status_percent = pd.crosstab(
        selected["Department"],
        selected["Receipt_Status"],
        normalize="index",
    ) * 100
    department_status_percent = department_status_percent.reindex(columns=STATUS_ORDER, fill_value=0).reset_index()
    print_section("7B. RECEIPT STATUS SHARE BY DEPARTMENT (%)", department_status_percent)
    for _, row in department_status_percent.iterrows():
        for status in STATUS_ORDER:
            collector.add("Department Receipt Status Share", "Share_Pct", row["Department"], status, row[status])
            count = department_status_counts.loc[row["Department"], status] if status in department_status_counts.columns else 0
            collector.add("Department Receipt Status Count", "Receipt_Count", row["Department"], status, count)

    refunded_gross = money(selected.loc[selected["Receipt_Status"] == "Refunded", "Gross_Sales"].sum())
    voided_gross = money(selected.loc[selected["Receipt_Status"] == "Voided", "Gross_Sales"].sum())
    status_loss_table = pd.DataFrame([
        {"Loss_Category": "Refunded Gross Sales", "Gross_Sales": refunded_gross},
        {"Loss_Category": "Voided Gross Sales", "Gross_Sales": voided_gross},
        {"Loss_Category": "Combined Refund and Void Gross Sales", "Gross_Sales": refunded_gross + voided_gross},
    ])
    print_section("7C. REFUND AND VOID GROSS SALES AUDIT", status_loss_table)
    for _, row in status_loss_table.iterrows():
        collector.add("Refund and Void Loss Audit", "Gross_Sales", "Loss Category", row["Loss_Category"], row["Gross_Sales"])

    correlation = selected["Checkout_Seconds"].corr(selected["Cashier_Rating"], method="pearson")
    collector.add("Checkout Speed and Cashier Rating", "Pearson_Correlation", "All Receipts", city_label, correlation)
    speed_bins = [-np.inf, 30, 60, 120, np.inf]
    speed_labels = ["<=30s", "31-60s", "61-120s", ">120s"]
    speed_group = pd.cut(selected["Checkout_Seconds"], bins=speed_bins, labels=speed_labels)
    speed_table = selected.assign(Checkout_Speed_Bucket=speed_group).groupby(
        "Checkout_Speed_Bucket", observed=False
    ).agg(
        Mean_Cashier_Rating=("Cashier_Rating", "mean"),
        Receipt_Count=("Receipt_ID", "count"),
    ).reindex(speed_labels).reset_index()
    speed_table["Mean_Cashier_Rating"] = speed_table["Mean_Cashier_Rating"].round(2)
    print_section("8A. CHECKOUT SPEED VS CASHIER RATING", f"Pearson correlation: {correlation:.4f}" if pd.notna(correlation) else "Pearson correlation: not available")
    print_section("8B. RATING BY CHECKOUT SPEED BUCKET", speed_table)
    collector.add_table("Checkout Speed Buckets", ["Mean_Cashier_Rating", "Receipt_Count"], speed_table, "Checkout_Speed_Bucket", "Checkout_Speed_Bucket")

    discount = settled["Promo_Discount"]
    settled = settled.copy()
    settled["Promo_Tier"] = np.select(
        [discount.eq(0), discount.gt(0) & discount.le(0.10), discount.gt(0.10) & discount.le(0.20)],
        PROMO_ORDER[:3],
        default=PROMO_ORDER[3],
    )
    promo_table = settled.groupby("Promo_Tier").agg(
        Average_Units_Per_Basket=("Units_Sold", "mean"),
        Average_Net_Sales_Per_Basket=("Net_Sales", "mean"),
        Receipt_Count=("Receipt_ID", "count"),
    ).reindex(PROMO_ORDER).reset_index()
    print_section("9. PROMO DISCOUNT TIER BASKET ELASTICITY", promo_table)
    collector.add_table(
        "Promo Discount Tier Basket Elasticity",
        ["Average_Units_Per_Basket", "Average_Net_Sales_Per_Basket", "Receipt_Count"],
        promo_table,
        "Promo_Tier",
        "Promo_Tier",
    )

    tender_table = settled.groupby("Tender_Type", as_index=False).agg(
        Receipt_Count=("Receipt_ID", "count"),
        Net_Sales=("Net_Sales", "sum"),
    )
    tender_total_sales = tender_table["Net_Sales"].sum()
    tender_table["Sales_Share_Pct"] = np.where(
        tender_total_sales != 0,
        tender_table["Net_Sales"] / tender_total_sales * 100,
        0.0,
    )
    tender_table["ABV"] = np.where(
        tender_table["Receipt_Count"] > 0,
        tender_table["Net_Sales"] / tender_table["Receipt_Count"],
        0.0,
    )
    tender_table = tender_table.sort_values("Net_Sales", ascending=False)
    print_section("10A. TENDER TYPE ADOPTION", tender_table)
    collector.add_table("Tender Type Adoption", ["Receipt_Count", "Net_Sales", "Sales_Share_Pct", "ABV"], tender_table, "Tender_Type", "Tender_Type")

    tender_city_share = pd.crosstab(
        settled["Tender_Type"],
        settled["Store_City"],
        normalize="columns",
    ) * 100
    city_columns = [city for city in CITY_ORDER if city in tender_city_share.columns]
    tender_city_share = tender_city_share.reindex(columns=city_columns, fill_value=0).round(2)
    print_section("10B. TENDER TYPE SHARE BY CITY (%)", tender_city_share.reset_index())
    for tender_type in tender_city_share.index:
        for city in tender_city_share.columns:
            collector.add("Tender Share by City", "Share_Pct", city, tender_type, tender_city_share.loc[tender_type, city])

    summary = collector.to_frame()
    SUMMARY_FILE.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(SUMMARY_FILE, index=False)
    print("\n" + "=" * 72)
    print(f"KPI summary exported to: {SUMMARY_FILE}")
    print(f"KPI summary rows: {len(summary):,}")
    print("Analysis completed successfully.")
    return summary


def main():
    parser = argparse.ArgumentParser(
        description="Analyze City Pulse POS receipts and export a KPI summary."
    )
    parser.add_argument(
        "--city",
        default="ALL",
        help="Filter by city: ALL, Mumbai, Pune, Bengaluru, Delhi, or Hyderabad.",
    )
    args = parser.parse_args()

    city_key = args.city.strip().lower()
    if city_key not in CITY_NAMES:
        parser.error("Unknown city. Use ALL, Mumbai, Pune, Bengaluru, Delhi, or Hyderabad.")
    city_filter = CITY_NAMES[city_key]

    if not CLEAN_FILE.exists():
        raise FileNotFoundError(
            f"Cleaned dataset not found: {CLEAN_FILE}. Run 'python scripts/clean.py' first."
        )

    data = pd.read_csv(CLEAN_FILE, parse_dates=["Txn_Date"])
    required_columns = [
        "Receipt_ID", "Txn_Date", "Store_City", "Store_Region", "Register_ID",
        "Shift_Name", "Department", "Item_SKU", "Units_Sold", "Unit_Price",
        "Promo_Discount", "Tender_Type", "Receipt_Status", "Cashier_Rating",
        "Checkout_Seconds", "Gross_Sales", "Net_Sales", "Txn_Month", "Txn_DayOfWeek",
    ]
    missing_columns = [column for column in required_columns if column not in data.columns]
    if missing_columns:
        raise ValueError(f"The cleaned dataset is missing required columns: {missing_columns}")

    run_analysis(data, city_filter)


if __name__ == "__main__":
    main()
