"""Gold layer: store KPIs from silver POS data.

Reads ``data/silver_data.csv`` (or ``--input``), prints the 10 gold analysis
tables, and exports each summary as a CSV to ``reports/gold_*.csv``.
Supports ``--city`` filtering (default ``ALL``); city names are
case-insensitive and common aliases (Bangalore, New Delhi, hyd) are accepted.
Sales KPIs use Settled receipts only, except the status audit (all receipts)
and the checkout-speed vs rating analysis (all receipts), per the brief.
"""

import argparse
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

DOW_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SHIFT_ORDER = ["Morning", "Afternoon", "Evening", "Weekend-Peak"]
REGISTER_ORDER = [f"POS-0{i}" for i in range(1, 9)] + ["MOBILE-POS"]
PROMO_TIER_ORDER = ["0% (Full Price)", "1%–10% (Low)", "11%–20% (Medium)", ">20% (Deep)"]
SPEED_ORDER = ["<=30s", "31-60s", "61-120s", ">120s"]
STATUS_ORDER = ["Settled", "Refunded", "Voided", "Hold"]

CITY_ALIASES = {
    "bangalore": "Bengaluru", "new delhi": "Delhi",
    "hyd": "Hyderabad", "mumabi": "Mumbai",
}


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else BASE_DIR / p


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gold layer: City Pulse POS store KPIs.")
    parser.add_argument("--city", default="ALL",
                        help="Filter by Store_City (Mumbai, Pune, Bengaluru, Delhi, "
                             "Hyderabad) or ALL (default).")
    parser.add_argument("--input", default="data/silver_data.csv",
                        help="Silver input CSV (default: data/silver_data.csv).")
    parser.add_argument("--reports-dir", default="reports",
                        help="Directory for gold_*.csv outputs (default: reports).")
    return parser.parse_args()


def print_section(title: str, table: pd.DataFrame) -> None:
    print(f"\n{'=' * 72}\n{title}\n{'=' * 72}")
    print(table.to_string(index=False))


def save(table: pd.DataFrame, reports_dir: Path, filename: str) -> Path:
    path = reports_dir / filename
    table.to_csv(path, index=False)
    print(f"Saved {path} ({len(table)} rows)")
    return path


def main() -> None:
    args = parse_args()
    input_path = resolve(args.input)
    reports_dir = resolve(args.reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(input_path)
    valid_cities = sorted(df["Store_City"].dropna().unique().tolist())

    city_arg = args.city.strip()
    if city_arg.upper() == "ALL":
        city_name = "ALL"
    else:
        key = CITY_ALIASES.get(city_arg.lower(), city_arg.lower())
        matched = [c for c in valid_cities if c.lower() == key]
        if not matched:
            raise ValueError(
                f"Unknown city {args.city!r}. Available cities: "
                f"{', '.join(valid_cities)} or ALL.")
        city_name = matched[0]
        df = df[df["Store_City"] == city_name].copy()

    settled = df[df["Receipt_Status"] == "Settled"].copy()
    total_net_sales = round(float(settled["Net_Sales"].sum()), 2)

    # 1. Executive POS topline KPIs (settled receipts).
    gross = round(float(settled["Gross_Sales"].sum()), 2)
    promo_amount = round(float(settled["Promo_Amount"].sum()), 2)
    abv = round(total_net_sales / len(settled), 2) if len(settled) else 0.0
    topline = pd.DataFrame([
        ("Total_Settled_Receipts", int(len(settled))),
        ("Total_Units_Sold", int(settled["Units_Sold"].sum())),
        ("Gross_Sales_USD", gross),
        ("Total_Promo_Discount_USD", promo_amount),
        ("Net_Sales_USD", total_net_sales),
        ("Average_Basket_Value_USD", abv),
    ], columns=["Metric", "Value"])
    print_section(f"1. Executive POS Topline KPIs (City: {city_name})", topline)
    save(topline, reports_dir, "gold_executive_topline.csv")

    # 2. City & region sales leaderboard (settled).
    city_lb = (settled.groupby(["Store_Region", "Store_City"], as_index=False)
               .agg(Receipt_Count=("Receipt_ID", "count"), Net_Sales=("Net_Sales", "sum"))
               .sort_values("Net_Sales", ascending=False))
    city_lb["ABV"] = (city_lb["Net_Sales"] / city_lb["Receipt_Count"]).round(2)
    city_lb["Sales_Share_Pct"] = (
        city_lb["Net_Sales"] / total_net_sales * 100.0 if total_net_sales else 0.0).round(2)
    city_lb["Net_Sales"] = city_lb["Net_Sales"].round(2)
    print_section("2. City & Region Sales Leaderboard", city_lb)
    save(city_lb, reports_dir, "gold_city_leaderboard.csv")

    # 3. Department performance & top 5 SKUs (settled).
    dept = (settled.groupby("Department", as_index=False)
            .agg(Receipt_Count=("Receipt_ID", "count"), Units_Sold=("Units_Sold", "sum"),
                 Net_Sales=("Net_Sales", "sum"),
                 Avg_Promo_Discount_Pct=("Promo_Discount", lambda s: s.mean() * 100.0))
            .sort_values("Net_Sales", ascending=False))
    dept["Net_Sales"] = dept["Net_Sales"].round(2)
    dept["Avg_Promo_Discount_Pct"] = dept["Avg_Promo_Discount_Pct"].round(2)
    print_section("3a. Department Performance", dept)
    save(dept, reports_dir, "gold_department_performance.csv")

    top5 = (settled.groupby(["Item_SKU", "Department"], as_index=False)
            .agg(Units_Sold=("Units_Sold", "sum"), Net_Sales=("Net_Sales", "sum"),
                 Receipt_Count=("Receipt_ID", "count"),
                 Avg_Promo_Discount_Pct=("Promo_Discount", lambda s: s.mean() * 100.0))
            .sort_values("Net_Sales", ascending=False).head(5))
    top5["Net_Sales"] = top5["Net_Sales"].round(2)
    top5["Avg_Promo_Discount_Pct"] = top5["Avg_Promo_Discount_Pct"].round(2)
    print_section("3b. Top 5 Item_SKUs by Net Sales", top5)
    save(top5, reports_dir, "gold_top5_skus.csv")

    # 4. Monthly trend & MoM growth (settled).
    monthly = (settled.groupby("Txn_Month", as_index=False)
               .agg(Receipt_Count=("Receipt_ID", "count"), Net_Sales=("Net_Sales", "sum"))
               .sort_values("Txn_Month"))
    monthly["Net_Sales"] = monthly["Net_Sales"].round(2)
    monthly["MoM_Growth_Pct"] = (monthly["Net_Sales"].pct_change() * 100.0).round(2)
    print_section("4. Monthly POS Sales Trend & MoM Growth", monthly)
    save(monthly, reports_dir, "gold_monthly_trend.csv")

    # 5. Day-of-week & shift performance (settled).
    dow = (settled.groupby("Txn_DayOfWeek", as_index=False)
           .agg(Receipt_Count=("Receipt_ID", "count"), Net_Sales=("Net_Sales", "sum")))
    dow["Txn_DayOfWeek"] = pd.Categorical(dow["Txn_DayOfWeek"],
                                          categories=DOW_ORDER, ordered=True)
    dow = (dow.sort_values("Txn_DayOfWeek")
           .set_index("Txn_DayOfWeek").reindex(DOW_ORDER).reset_index())
    dow["Receipt_Count"] = dow["Receipt_Count"].fillna(0).astype(int)
    dow["Net_Sales"] = dow["Net_Sales"].fillna(0.0)
    dow["ABV"] = (dow["Net_Sales"] / dow["Receipt_Count"].replace(0, pd.NA)).round(2)
    dow["Net_Sales"] = dow["Net_Sales"].round(2)
    print_section("5a. Day-of-Week Performance", dow)
    save(dow, reports_dir, "gold_day_of_week.csv")

    shift = (settled.groupby("Shift_Name", as_index=False)
             .agg(Receipt_Count=("Receipt_ID", "count"), Net_Sales=("Net_Sales", "sum")))
    shift["Shift_Name"] = pd.Categorical(shift["Shift_Name"],
                                         categories=SHIFT_ORDER, ordered=True)
    shift = shift.sort_values("Shift_Name")
    shift["ABV"] = (shift["Net_Sales"] / shift["Receipt_Count"]).round(2)
    shift["Net_Sales"] = shift["Net_Sales"].round(2)
    print_section("5b. Shift Performance", shift)
    save(shift, reports_dir, "gold_shift_performance.csv")

    # 6. Register utilisation & terminal throughput (settled).
    register = (settled.groupby("Register_ID", as_index=False)
                .agg(Settled_Receipts=("Receipt_ID", "count"),
                     Net_Sales=("Net_Sales", "sum"),
                     Median_Checkout_Seconds=("Checkout_Seconds", "median")))
    register["Register_ID"] = pd.Categorical(register["Register_ID"],
                                             categories=REGISTER_ORDER, ordered=True)
    register = (register.sort_values("Register_ID")
                .set_index("Register_ID").reindex(REGISTER_ORDER).reset_index())
    register["Settled_Receipts"] = register["Settled_Receipts"].fillna(0).astype(int)
    register["Net_Sales"] = register["Net_Sales"].fillna(0.0).round(2)
    register["Median_Checkout_Seconds"] = register["Median_Checkout_Seconds"].round(1)
    print_section("6. Register Utilisation & Terminal Throughput", register)
    save(register, reports_dir, "gold_register_utilization.csv")

    # 7. Receipt status & void/refund loss audit (all receipts).
    status = (df.groupby("Receipt_Status", as_index=False)
              .agg(Receipt_Count=("Receipt_ID", "count"),
                   Gross_Sales=("Gross_Sales", "sum"),
                   Sales_Lost=("Sales_Lost", "sum")))
    status["Share_Pct"] = (status["Receipt_Count"] / len(df) * 100.0).round(2)
    status["Gross_Sales"] = status["Gross_Sales"].round(2)
    status["Sales_Lost"] = status["Sales_Lost"].round(2)
    status["Receipt_Status"] = pd.Categorical(status["Receipt_Status"],
                                              categories=STATUS_ORDER, ordered=True)
    status = status.sort_values("Receipt_Status")
    print_section("7a. Receipt Status Breakdown (All Receipts)", status)
    save(status, reports_dir, "gold_receipt_status_overall.csv")

    status_by_dept = (pd.crosstab(df["Department"], df["Receipt_Status"],
                                  normalize="index") * 100.0).round(2).reset_index()
    for col in STATUS_ORDER:
        if col not in status_by_dept.columns:
            status_by_dept[col] = 0.0
    status_by_dept = status_by_dept[["Department"] + STATUS_ORDER]
    print_section("7b. Receipt Status Share (%) by Department", status_by_dept)
    save(status_by_dept, reports_dir, "gold_receipt_status_by_department.csv")

    lost = df[df["Receipt_Status"].isin(["Refunded", "Voided"])]
    print(f"\nGross Sales Lost -> Refunded: "
          f"${lost[lost['Receipt_Status'] == 'Refunded']['Gross_Sales'].sum():,.2f} | "
          f"Voided: ${lost[lost['Receipt_Status'] == 'Voided']['Gross_Sales'].sum():,.2f} | "
          f"Combined: ${float(lost['Gross_Sales'].sum()):,.2f}")

    # 8. Checkout speed vs cashier rating (all receipts).
    pearson_r = round(float(df["Checkout_Seconds"].corr(df["Cashier_Rating"])), 4)
    speed = (df.groupby("Checkout_Speed_Bucket", observed=False, as_index=False)
             .agg(Receipt_Count=("Receipt_ID", "count"),
                  Mean_Cashier_Rating=("Cashier_Rating", "mean")))
    speed["Checkout_Speed_Bucket"] = pd.Categorical(
        speed["Checkout_Speed_Bucket"], categories=SPEED_ORDER, ordered=True)
    speed = speed.sort_values("Checkout_Speed_Bucket")
    speed["Mean_Cashier_Rating"] = speed["Mean_Cashier_Rating"].round(2)
    print_section(f"8. Checkout Speed vs Cashier Rating (Pearson r = {pearson_r})", speed)
    save(speed, reports_dir, "gold_speed_vs_rating.csv")

    # 9. Promo tier basket elasticity (settled).
    promo = (settled.groupby("Promo_Tier", observed=False, as_index=False)
             .agg(Receipt_Count=("Receipt_ID", "count"),
                  Avg_Units_Per_Basket=("Units_Sold", "mean"),
                  Avg_Net_Sales_Per_Basket=("Net_Sales", "mean")))
    promo["Promo_Tier"] = pd.Categorical(promo["Promo_Tier"],
                                         categories=PROMO_TIER_ORDER, ordered=True)
    promo = promo.sort_values("Promo_Tier")
    promo["Avg_Units_Per_Basket"] = promo["Avg_Units_Per_Basket"].round(2)
    promo["Avg_Net_Sales_Per_Basket"] = promo["Avg_Net_Sales_Per_Basket"].round(2)
    print_section("9. Promo Discount Tier Basket Elasticity", promo)
    save(promo, reports_dir, "gold_promo_tier_elasticity.csv")

    # 10. Tender adoption & city cross-tabulation (settled).
    tender = (settled.groupby("Tender_Type", as_index=False)
              .agg(Receipt_Count=("Receipt_ID", "count"), Net_Sales=("Net_Sales", "sum"))
              .sort_values("Net_Sales", ascending=False))
    tender["Sales_Share_Pct"] = (
        tender["Net_Sales"] / total_net_sales * 100.0 if total_net_sales else 0.0).round(2)
    tender["ABV"] = (tender["Net_Sales"] / tender["Receipt_Count"]).round(2)
    tender["Net_Sales"] = tender["Net_Sales"].round(2)
    print_section("10a. Tender Type Adoption (Settled Receipts)", tender)
    save(tender, reports_dir, "gold_tender_adoption.csv")

    tender_city = (pd.crosstab(settled["Store_City"], settled["Tender_Type"],
                               normalize="index") * 100.0).round(2).reset_index()
    print_section("10b. Tender Type Share (%) by Store_City", tender_city)
    save(tender_city, reports_dir, "gold_tender_by_city.csv")

    print(f"\nGold layer complete for city={city_name}. "
          f"All summaries saved under {reports_dir}")


if __name__ == "__main__":
    main()
