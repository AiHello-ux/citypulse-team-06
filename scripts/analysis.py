import argparse
from pathlib import Path
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
CLEAN_PATH = BASE_DIR / 'data' / 'cleaned_pos_data.csv'
KPI_SUMMARY_PATH = BASE_DIR / 'data' / 'pos_kpi_summary.csv'


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description='Run City Pulse POS business analytics on cleaned POS data.'
    )
    parser.add_argument(
        '--city',
        type=str,
        default='ALL',
        help='Filter analytics by Store_City (Mumbai, Pune, Bengaluru, Delhi, Hyderabad) or ALL.',
    )
    return parser.parse_args()


def print_section(title: str, df_table: pd.DataFrame) -> None:
    sep = '=' * 72
    print(f'\n{sep}')
    print(title)
    print(sep)
    print(df_table.to_string(index=False))


def kpi_executive_topline(settled: pd.DataFrame, city_name: str, add_summary) -> float:
    total_settled_receipts = int(len(settled))
    total_units_sold = int(settled['Units_Sold'].sum())
    gross_sales = round(float(settled['Gross_Sales'].sum()), 2)
    net_sales = round(float(settled['Net_Sales'].sum()), 2)
    total_promo_discount = round(gross_sales - net_sales, 2)
    abv = round(net_sales / total_settled_receipts, 2) if total_settled_receipts else 0.0

    topline_df = pd.DataFrame(
        [
            {'Metric': 'Total Settled Receipts', 'Value': f'{total_settled_receipts:,}'},
            {'Metric': 'Total Units Sold', 'Value': f'{total_units_sold:,}'},
            {'Metric': 'Gross Sales ($)', 'Value': f'${gross_sales:,.2f}'},
            {'Metric': 'Total Promo Discount ($)', 'Value': f'${total_promo_discount:,.2f}'},
            {'Metric': 'Net Sales ($)', 'Value': f'${net_sales:,.2f}'},
            {'Metric': 'Average Basket Value (ABV)', 'Value': f'${abv:,.2f}'},
        ]
    )
    print_section(f'1. Executive POS Topline KPIs (City: {city_name})', topline_df)
    for m, v in [
        ('Total_Settled_Receipts', total_settled_receipts),
        ('Total_Units_Sold', total_units_sold),
        ('Gross_Sales_USD', gross_sales),
        ('Total_Promo_Discount_USD', total_promo_discount),
        ('Net_Sales_USD', net_sales),
        ('Average_Basket_Value_USD', abv),
    ]:
        add_summary('1_Executive_Topline', 'Overall', m, v)
    return net_sales


def kpi_city_region_leaderboard(settled: pd.DataFrame, net_sales: float, add_summary) -> None:
    city_lb = (
        settled.groupby(['Store_Region', 'Store_City'], as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Net_Sales=('Net_Sales', 'sum'),
        )
        .sort_values('Net_Sales', ascending=False)
    )
    city_lb['ABV'] = (city_lb['Net_Sales'] / city_lb['Receipt_Count']).round(2)
    city_lb['Sales_Share_Pct'] = (
        city_lb['Net_Sales'] / net_sales * 100.0 if net_sales else 0.0
    ).round(2)
    city_lb['Net_Sales'] = city_lb['Net_Sales'].round(2)
    print_section('2. City & Region Sales Leaderboard', city_lb)
    for _, r in city_lb.iterrows():
        reg = r['Store_Region']
        city = r['Store_City']
        dim = f'{reg} | {city}'
        add_summary('2_City_Leaderboard', dim, 'Net_Sales_USD', r['Net_Sales'])
        add_summary('2_City_Leaderboard', dim, 'Sales_Share_Pct', r['Sales_Share_Pct'])


def kpi_department_and_top_skus(settled: pd.DataFrame, add_summary) -> None:
    dept_perf = (
        settled.groupby('Department', as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Units_Sold=('Units_Sold', 'sum'),
            Net_Sales=('Net_Sales', 'sum'),
            Avg_Promo_Discount_Pct=('Promo_Discount', lambda s: round(s.mean() * 100.0, 2)),
        )
        .sort_values('Net_Sales', ascending=False)
    )
    dept_perf['Net_Sales'] = dept_perf['Net_Sales'].round(2)
    print_section('3a. Department Performance', dept_perf)
    for _, r in dept_perf.iterrows():
        add_summary('3_Department_Perf', r['Department'], 'Net_Sales_USD', r['Net_Sales'])

    top5_skus = (
        settled.groupby(['Item_SKU', 'Department'], as_index=False)
        .agg(
            Units_Sold=('Units_Sold', 'sum'),
            Net_Sales=('Net_Sales', 'sum'),
            Avg_Promo_Discount_Pct=('Promo_Discount', lambda s: round(s.mean() * 100.0, 2)),
        )
        .sort_values('Net_Sales', ascending=False)
        .head(5)
    )
    top5_skus['Net_Sales'] = top5_skus['Net_Sales'].round(2)
    print_section('3b. Top 5 Item_SKUs by Net Sales', top5_skus)
    for _, r in top5_skus.iterrows():
        add_summary('3_Top5_SKUs', r['Item_SKU'], 'Net_Sales_USD', r['Net_Sales'])


def kpi_monthly_trend(settled: pd.DataFrame, add_summary) -> None:
    monthly = (
        settled.groupby('Txn_Month', as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Net_Sales=('Net_Sales', 'sum'),
        )
        .sort_values('Txn_Month')
    )
    monthly['Net_Sales'] = monthly['Net_Sales'].round(2)
    monthly['MoM_Growth_Pct'] = (monthly['Net_Sales'].pct_change() * 100.0).round(2)
    print_section('4. Monthly POS Sales Trend & MoM Growth', monthly)
    for _, r in monthly.iterrows():
        add_summary('4_Monthly_Trend', r['Txn_Month'], 'Net_Sales_USD', r['Net_Sales'])


def kpi_dow_and_shift(settled: pd.DataFrame, add_summary) -> None:
    dow_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    dow_perf = (
        settled.groupby('Txn_DayOfWeek', as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Net_Sales=('Net_Sales', 'sum'),
        )
    )
    dow_perf['Txn_DayOfWeek'] = pd.Categorical(dow_perf['Txn_DayOfWeek'], categories=dow_order, ordered=True)
    dow_perf = dow_perf.sort_values('Txn_DayOfWeek')
    dow_perf['ABV'] = (dow_perf['Net_Sales'] / dow_perf['Receipt_Count']).round(2)
    dow_perf['Net_Sales'] = dow_perf['Net_Sales'].round(2)
    print_section('5a. Day-of-Week Performance', dow_perf)

    shift_order = ['Morning', 'Afternoon', 'Evening', 'Weekend-Peak']
    shift_perf = (
        settled.groupby('Shift_Name', as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Net_Sales=('Net_Sales', 'sum'),
        )
    )
    shift_perf['Shift_Name'] = pd.Categorical(shift_perf['Shift_Name'], categories=shift_order, ordered=True)
    shift_perf = shift_perf.sort_values('Shift_Name')
    shift_perf['ABV'] = (shift_perf['Net_Sales'] / shift_perf['Receipt_Count']).round(2)
    shift_perf['Net_Sales'] = shift_perf['Net_Sales'].round(2)
    print_section('5b. Shift Performance', shift_perf)
    for _, r in shift_perf.iterrows():
        add_summary('5_Shift_Perf', str(r['Shift_Name']), 'Net_Sales_USD', r['Net_Sales'])


def kpi_register_throughput(settled: pd.DataFrame, add_summary) -> None:
    reg_perf = (
        settled.groupby('Register_ID', as_index=False)
        .agg(
            Settled_Receipts=('Receipt_ID', 'count'),
            Net_Sales=('Net_Sales', 'sum'),
            Median_Checkout_Seconds=('Checkout_Seconds', 'median'),
        )
        .sort_values('Net_Sales', ascending=False)
    )
    reg_perf['Net_Sales'] = reg_perf['Net_Sales'].round(2)
    reg_perf['Median_Checkout_Seconds'] = reg_perf['Median_Checkout_Seconds'].round(1)
    print_section('6. Register Utilization & Terminal Throughput', reg_perf)
    for _, r in reg_perf.iterrows():
        add_summary('6_Register_Throughput', r['Register_ID'], 'Settled_Receipts', int(r['Settled_Receipts']))


def kpi_receipt_status_loss_audit(df: pd.DataFrame, add_summary) -> None:
    total_all = len(df)
    status_overall = (
        df.groupby('Receipt_Status', as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Gross_Sales=('Gross_Sales', 'sum'),
        )
        .sort_values('Receipt_Count', ascending=False)
    )
    status_overall['Pct_Share'] = (status_overall['Receipt_Count'] / total_all * 100.0).round(2)
    status_overall['Gross_Sales'] = status_overall['Gross_Sales'].round(2)
    print_section('7a. Receipt Status Overall Breakdown', status_overall)

    status_dept = pd.crosstab(
        df['Department'], df['Receipt_Status'], normalize='index'
    ).mul(100.0).round(2).reset_index()
    print_section('7b. Receipt Status Share (%) by Department', status_dept)

    refund_void_loss = round(
        float(df[df['Receipt_Status'].isin(['Refunded', 'Voided'])]['Gross_Sales'].sum()), 2
    )
    refund_loss = round(float(df[df['Receipt_Status'] == 'Refunded']['Gross_Sales'].sum()), 2)
    void_loss = round(float(df[df['Receipt_Status'] == 'Voided']['Gross_Sales'].sum()), 2)
    print(f'\nGross Sales Lost -> Refunded: ${refund_loss:,.2f} | Voided: ${void_loss:,.2f} | Combined: ${refund_void_loss:,.2f}')
    add_summary('7_Loss_Audit', 'Refunded_and_Voided', 'Gross_Sales_Lost_USD', refund_void_loss)


def kpi_speed_vs_rating(df: pd.DataFrame, add_summary) -> None:
    pearson_r = round(float(df['Checkout_Seconds'].corr(df['Cashier_Rating'])), 4)
    speed_bins = [0, 30, 60, 120, float('inf')]
    speed_labels = ['<=30s', '31-60s', '61-120s', '>120s']
    df['Speed_Bucket'] = pd.cut(df['Checkout_Seconds'], bins=speed_bins, labels=speed_labels, include_lowest=True)
    speed_summary = (
        df.groupby('Speed_Bucket', observed=False, as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Mean_Cashier_Rating=('Cashier_Rating', 'mean'),
        )
    )
    speed_summary['Mean_Cashier_Rating'] = speed_summary['Mean_Cashier_Rating'].round(2)
    print_section(f'8. Checkout Speed vs. Cashier Rating (Pearson r = {pearson_r})', speed_summary)
    add_summary('8_Speed_Rating_Corr', 'All_Receipts', 'Pearson_r', pearson_r)


def kpi_promo_elasticity(settled: pd.DataFrame, add_summary) -> None:
    promo_bins = [-0.001, 0.0, 0.10, 0.20, 1.0]
    promo_labels = ['0% (Full Price)', '1%-10% (Low)', '11%-20% (Medium)', '>20% (Deep)']
    settled['Promo_Tier'] = pd.cut(settled['Promo_Discount'], bins=promo_bins, labels=promo_labels)
    promo_summary = (
        settled.groupby('Promo_Tier', observed=False, as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Avg_Units_Per_Basket=('Units_Sold', 'mean'),
            Avg_Net_Sales_Per_Basket=('Net_Sales', 'mean'),
        )
    )
    promo_summary['Avg_Units_Per_Basket'] = promo_summary['Avg_Units_Per_Basket'].round(2)
    promo_summary['Avg_Net_Sales_Per_Basket'] = promo_summary['Avg_Net_Sales_Per_Basket'].round(2)
    print_section('9. Promo Discount Tier Basket Elasticity', promo_summary)
    for _, r in promo_summary.iterrows():
        add_summary('9_Promo_Elasticity', str(r['Promo_Tier']), 'Avg_Net_Sales_Per_Basket_USD', r['Avg_Net_Sales_Per_Basket'])


def kpi_tender_adoption(settled: pd.DataFrame, net_sales: float, add_summary) -> None:
    tender_perf = (
        settled.groupby('Tender_Type', as_index=False)
        .agg(
            Receipt_Count=('Receipt_ID', 'count'),
            Net_Sales=('Net_Sales', 'sum'),
        )
        .sort_values('Net_Sales', ascending=False)
    )
    tender_perf['Sales_Share_Pct'] = (
        tender_perf['Net_Sales'] / net_sales * 100.0 if net_sales else 0.0
    ).round(2)
    tender_perf['ABV'] = (tender_perf['Net_Sales'] / tender_perf['Receipt_Count']).round(2)
    tender_perf['Net_Sales'] = tender_perf['Net_Sales'].round(2)
    print_section('10a. Tender Type Adoption (Settled Receipts)', tender_perf)

    tender_ct = pd.crosstab(
        settled['Store_City'], settled['Tender_Type'], normalize='index'
    ).mul(100.0).round(2).reset_index()
    print_section('10b. Tender Type Share (%) by Store_City', tender_ct)
    for _, r in tender_perf.iterrows():
        add_summary('10_Tender_Adoption', r['Tender_Type'], 'Sales_Share_Pct', r['Sales_Share_Pct'])


def main() -> None:
    args = parse_args()
    city_arg = args.city.strip()

    df = pd.read_csv(CLEAN_PATH)
    valid_cities = sorted(df['Store_City'].unique().tolist())

    if city_arg.upper() != 'ALL':
        matched = [c for c in valid_cities if c.lower() == city_arg.lower()]
        if not matched:
            cities_str = ', '.join(valid_cities)
            raise ValueError(
                f'Unknown city {city_arg}. Available cities: {cities_str} or ALL.'
            )
        city_name = matched[0]
        df = df[df['Store_City'] == city_name].copy()
    else:
        city_name = 'ALL'

    settled = df[df['Receipt_Status'] == 'Settled'].copy()
    summary_records = []

    def add_summary(section: str, dimension: str, metric: str, value) -> None:
        summary_records.append(
            {
                'City_Filter': city_name,
                'Section': section,
                'Dimension': dimension,
                'Metric': metric,
                'Value': value,
            }
        )

    net_sales = kpi_executive_topline(settled, city_name, add_summary)
    kpi_city_region_leaderboard(settled, net_sales, add_summary)
    kpi_department_and_top_skus(settled, add_summary)
    kpi_monthly_trend(settled, add_summary)
    kpi_dow_and_shift(settled, add_summary)
    kpi_register_throughput(settled, add_summary)
    kpi_receipt_status_loss_audit(df, add_summary)
    kpi_speed_vs_rating(df, add_summary)
    kpi_promo_elasticity(settled, add_summary)
    kpi_tender_adoption(settled, net_sales, add_summary)

    summary_df = pd.DataFrame(summary_records)
    summary_df.to_csv(KPI_SUMMARY_PATH, index=False)
    print(f'\nSaved KPI summary to: {KPI_SUMMARY_PATH} ({len(summary_df)} rows)')


if __name__ == '__main__':
    main()