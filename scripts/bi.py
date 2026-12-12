"""BI layer: charts for leadership from silver data + gold summaries.

Reads ``data/silver_data.csv`` (for the speed/rating correlation) and the
``reports/gold_*.csv`` summaries written by ``gold.py``, then saves the 11
required PNG charts to ``reports/``. Run ``gold.py`` first.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

DOW_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SHIFT_ORDER = ["Morning", "Afternoon", "Evening", "Weekend-Peak"]
PROMO_TIER_ORDER = ["0% (Full Price)", "1%–10% (Low)", "11%–20% (Medium)", ">20% (Deep)"]
SPEED_ORDER = ["<=30s", "31-60s", "61-120s", ">120s"]
REGISTER_ORDER = [f"POS-0{i}" for i in range(1, 9)] + ["MOBILE-POS"]


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else BASE_DIR / p


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="BI layer: City Pulse POS charts.")
    parser.add_argument("--input", default="data/silver_data.csv",
                        help="Silver input CSV (default: data/silver_data.csv).")
    parser.add_argument("--reports-dir", default="reports",
                        help="Directory holding gold_*.csv and chart PNGs (default: reports).")
    return parser.parse_args()


def money(x: float) -> str:
    return f"${x:,.0f}"


def finish(fig, reports_dir: Path, filename: str) -> None:
    fig.tight_layout()
    path = reports_dir / filename
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {path}")


def style_ax(ax, title: str, xlabel: str = "", ylabel: str = ""):
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", labelsize=10)
    ax.tick_params(axis="y", labelsize=10)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_axisbelow(True)


def main() -> None:
    args = parse_args()
    silver_path = resolve(args.input)
    reports_dir = resolve(args.reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)

    def gold(name: str) -> pd.DataFrame:
        path = reports_dir / name
        if not path.exists():
            raise FileNotFoundError(
                f"Missing {path}. Run 'python scripts/gold.py --city ALL' first.")
        return pd.read_csv(path)

    silver = pd.read_csv(silver_path)
    topline = gold("gold_executive_topline.csv").set_index("Metric")["Value"]
    city_lb = gold("gold_city_leaderboard.csv")
    dept = gold("gold_department_performance.csv")
    top5 = gold("gold_top5_skus.csv")
    monthly = gold("gold_monthly_trend.csv")
    dow = gold("gold_day_of_week.csv")
    shift = gold("gold_shift_performance.csv")
    register = gold("gold_register_utilization.csv")
    status = gold("gold_receipt_status_overall.csv")
    speed = gold("gold_speed_vs_rating.csv")
    promo = gold("gold_promo_tier_elasticity.csv")
    tender_city = gold("gold_tender_by_city.csv")

    # 1. Executive KPI summary card.
    cards = [
        ("Settled Receipts", f"{int(topline['Total_Settled_Receipts']):,}"),
        ("Units Sold", f"{int(topline['Total_Units_Sold']):,}"),
        ("Gross Sales", f"${float(topline['Gross_Sales_USD']):,.2f}"),
        ("Promo Discount", f"${float(topline['Total_Promo_Discount_USD']):,.2f}"),
        ("Net Sales", f"${float(topline['Net_Sales_USD']):,.2f}"),
        ("Avg Basket Value", f"${float(topline['Average_Basket_Value_USD']):,.2f}"),
    ]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.set_xlim(0, 3)
    ax.set_ylim(0, 2)
    ax.axis("off")
    ax.set_title("City Pulse POS — Executive KPI Summary (Settled Receipts)",
                 fontsize=15, fontweight="bold", pad=16)
    for i, (label, value) in enumerate(cards):
        x, y = i % 3, 1 - (i // 3)
        box = FancyBboxPatch((x + 0.04, y + 0.12), 0.92, 0.68,
                             boxstyle="round,pad=0.02,rounding_size=0.06",
                             facecolor="#EAF2FB", edgecolor="#2F6690", linewidth=1.4)
        ax.add_patch(box)
        ax.text(x + 0.5, y + 0.62, label, ha="center", va="center",
                fontsize=12, color="#33475B")
        ax.text(x + 0.5, y + 0.36, value, ha="center", va="center",
                fontsize=17, fontweight="bold", color="#123B5C")
    finish(fig, reports_dir, "01_kpi_summary.png")

    # 2. Net sales by city with share labels.
    city_sorted = city_lb.sort_values("Net_Sales", ascending=True)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.barh(city_sorted["Store_City"], city_sorted["Net_Sales"], color="#2F6690")
    for bar, (_, r) in zip(bars, city_sorted.iterrows()):
        ax.text(bar.get_width() * 1.01, bar.get_y() + bar.get_height() / 2,
                f"{money(r['Net_Sales'])} ({r['Sales_Share_Pct']:.1f}%)",
                va="center", fontsize=10)
    ax.set_xlim(0, city_sorted["Net_Sales"].max() * 1.28)
    ax.xaxis.set_major_formatter(lambda v, _: money(v) if v >= 0 else "")
    style_ax(ax, "Net Sales by City (Settled Receipts)", "Net Sales ($)")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.grid(axis="y", visible=False)
    finish(fig, reports_dir, "02_city_sales.png")

    # 3. Net sales by department (horizontal).
    dept_sorted = dept.sort_values("Net_Sales", ascending=True)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.barh(dept_sorted["Department"], dept_sorted["Net_Sales"], color="#3A7CA5")
    for bar, val in zip(bars, dept_sorted["Net_Sales"]):
        ax.text(bar.get_width() * 1.01, bar.get_y() + bar.get_height() / 2,
                money(val), va="center", fontsize=10)
    ax.set_xlim(0, dept_sorted["Net_Sales"].max() * 1.22)
    ax.xaxis.set_major_formatter(lambda v, _: money(v) if v >= 0 else "")
    style_ax(ax, "Net Sales by Department (Settled Receipts)", "Net Sales ($)")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.grid(axis="y", visible=False)
    finish(fig, reports_dir, "03_department_sales.png")

    # 4. Top 5 SKUs by net sales.
    top5_sorted = top5.sort_values("Net_Sales", ascending=True)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.barh(top5_sorted["Item_SKU"], top5_sorted["Net_Sales"], color="#5B8C5A")
    for bar, val in zip(bars, top5_sorted["Net_Sales"]):
        ax.text(bar.get_width() * 1.01, bar.get_y() + bar.get_height() / 2,
                money(val), va="center", fontsize=10)
    ax.set_xlim(0, top5_sorted["Net_Sales"].max() * 1.22)
    ax.xaxis.set_major_formatter(lambda v, _: money(v) if v >= 0 else "")
    style_ax(ax, "Top 5 SKUs by Net Sales (Settled Receipts)", "Net Sales ($)")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.grid(axis="y", visible=False)
    finish(fig, reports_dir, "04_top5_skus.png")

    # 5. Monthly trend with MoM annotations.
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(monthly["Txn_Month"], monthly["Net_Sales"], marker="o",
            color="#2F6690", linewidth=2.2)
    for _, r in monthly.iterrows():
        label = money(r["Net_Sales"])
        if pd.notna(r["MoM_Growth_Pct"]):
            label += f"\n({r['MoM_Growth_Pct']:+.1f}%)"
        ax.annotate(label, (r["Txn_Month"], r["Net_Sales"]),
                    textcoords="offset points", xytext=(0, 10),
                    ha="center", fontsize=9)
    ax.yaxis.set_major_formatter(lambda v, _: money(v) if v >= 0 else "")
    plt.setp(ax.get_xticklabels(), rotation=0)
    style_ax(ax, "Monthly Net Sales Trend with MoM Growth (Settled Receipts)",
             "Month (2025)", "Net Sales ($)")
    ax.set_ylim(monthly["Net_Sales"].min() * 0.82, monthly["Net_Sales"].max() * 1.22)
    finish(fig, reports_dir, "05_monthly_trend.png")

    # 6. Two-panel: day of week and shift.
    dow["Txn_DayOfWeek"] = pd.Categorical(dow["Txn_DayOfWeek"],
                                          categories=DOW_ORDER, ordered=True)
    dow = dow.sort_values("Txn_DayOfWeek")
    short_days = [d[:3] for d in dow["Txn_DayOfWeek"].astype(str)]
    shift["Shift_Name"] = pd.Categorical(shift["Shift_Name"],
                                         categories=SHIFT_ORDER, ordered=True)
    shift = shift.sort_values("Shift_Name")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    axes[0].bar(short_days, dow["Net_Sales"], color="#2F6690")
    axes[0].yaxis.set_major_formatter(lambda v, _: money(v) if v >= 0 else "")
    style_ax(axes[0], "Net Sales by Day of Week", "", "Net Sales ($)")
    axes[1].bar(shift["Shift_Name"].astype(str), shift["Net_Sales"], color="#C17C3E")
    axes[1].yaxis.set_major_formatter(lambda v, _: money(v) if v >= 0 else "")
    style_ax(axes[1], "Net Sales by Store Shift", "Shift", "Net Sales ($)")
    plt.setp(axes[1].get_xticklabels(), rotation=18, ha="right")
    fig.suptitle("When Stores Perform — Day of Week & Shift (Settled Receipts)",
                 fontsize=14, fontweight="bold")
    finish(fig, reports_dir, "06_day_and_shift.png")

    # 7. Register utilisation: receipts (bars) + median checkout seconds (line).
    register["Register_ID"] = pd.Categorical(register["Register_ID"],
                                             categories=REGISTER_ORDER, ordered=True)
    register = register.sort_values("Register_ID")
    fig, ax = plt.subplots(figsize=(11, 5.5))
    bars = ax.bar(register["Register_ID"].astype(str), register["Settled_Receipts"],
                  color="#2F6690", alpha=0.85, label="Settled receipts")
    for bar, val in zip(bars, register["Settled_Receipts"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.5,
                f"{int(val)}", ha="center", fontsize=9)
    ax2 = ax.twinx()
    ax2.plot(register["Register_ID"].astype(str), register["Median_Checkout_Seconds"],
             color="#C0392B", marker="o", linewidth=2.2, label="Median checkout (s)")
    ax2.set_ylabel("Median Checkout Seconds", color="#C0392B")
    ax2.tick_params(axis="y", labelcolor="#C0392B")
    ax2.set_ylim(0, (register["Median_Checkout_Seconds"].max() or 1) * 1.6)
    style_ax(ax, "Register Utilisation & Median Checkout Time (Settled Receipts)",
             "Register", "Settled Receipts")
    handles1, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(handles1 + handles2, labels1 + labels2, loc="upper center",
              bbox_to_anchor=(0.5, -0.13), ncol=2, fontsize=9)
    finish(fig, reports_dir, "07_register_utilization.png")

    # 8. Receipt status distribution.
    status_sorted = status.sort_values("Share_Pct", ascending=True)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.barh(status_sorted["Receipt_Status"], status_sorted["Share_Pct"],
                   color=["#2F6690", "#C0392B", "#E67E22", "#7F8C8D"][:len(status_sorted)])
    for bar, (_, r) in zip(bars, status_sorted.iterrows()):
        ax.text(bar.get_width() + 0.7, bar.get_y() + bar.get_height() / 2,
                f"{r['Share_Pct']:.1f}% ({int(r['Receipt_Count']):,})",
                va="center", fontsize=10)
    ax.set_xlim(0, status_sorted["Share_Pct"].max() * 1.3)
    style_ax(ax, "Receipt Status Distribution (All Cleaned Receipts)",
             "Share of Receipts (%)")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.grid(axis="y", visible=False)
    finish(fig, reports_dir, "08_receipt_status.png")

    # 9. Mean cashier rating by checkout speed bucket (+ Pearson r in title).
    pearson_r = float(silver["Checkout_Seconds"].corr(silver["Cashier_Rating"]))
    speed["Checkout_Speed_Bucket"] = pd.Categorical(
        speed["Checkout_Speed_Bucket"], categories=SPEED_ORDER, ordered=True)
    speed = speed.sort_values("Checkout_Speed_Bucket")
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.bar(speed["Checkout_Speed_Bucket"].astype(str),
                  speed["Mean_Cashier_Rating"], color="#5B8C5A")
    for bar, val in zip(bars, speed["Mean_Cashier_Rating"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.08,
                f"{val:.2f}", ha="center", fontsize=11, fontweight="bold")
    ax.set_ylim(0, 5.0)
    style_ax(ax, f"Mean Cashier Rating by Checkout Speed (Pearson r = {pearson_r:.2f})",
             "Checkout Speed Bucket", "Mean Cashier Rating (1.0–5.0)")
    ax.grid(axis="x", visible=False)
    finish(fig, reports_dir, "09_speed_vs_rating.png")

    # 10. Average net sales per basket by promo tier.
    promo["Promo_Tier"] = pd.Categorical(promo["Promo_Tier"],
                                         categories=PROMO_TIER_ORDER, ordered=True)
    promo = promo.sort_values("Promo_Tier")
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.bar(promo["Promo_Tier"].astype(str), promo["Avg_Net_Sales_Per_Basket"],
                  color="#C17C3E")
    for bar, val in zip(bars, promo["Avg_Net_Sales_Per_Basket"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 6,
                money(val), ha="center", fontsize=11, fontweight="bold")
    ax.yaxis.set_major_formatter(lambda v, _: money(v) if v >= 0 else "")
    ax.set_ylim(0, promo["Avg_Net_Sales_Per_Basket"].max() * 1.18)
    plt.setp(ax.get_xticklabels(), rotation=12, ha="right")
    style_ax(ax, "Average Net Sales per Basket by Promo Tier (Settled Receipts)",
             "Promo Tier", "Avg Net Sales per Basket ($)")
    ax.grid(axis="x", visible=False)
    finish(fig, reports_dir, "10_promo_tier.png")

    # 11. Stacked tender share by city.
    tender_cols = [c for c in tender_city.columns if c != "Store_City"]
    tender_city = tender_city.set_index("Store_City")
    fig, ax = plt.subplots(figsize=(11, 5.8))
    bottom = pd.Series(0.0, index=tender_city.index)
    for col in tender_cols:
        vals = tender_city[col].fillna(0.0)
        ax.bar(tender_city.index.astype(str), vals, bottom=bottom, label=col)
        bottom = bottom + vals
    ax.set_ylim(0, 100)
    style_ax(ax, "Tender Type Share (%) by City (Settled Receipts)",
             "Store City", "Share of Settled Receipts (%)")
    ax.grid(axis="x", visible=False)
    ax.legend(title="Tender Type", ncol=3, fontsize=9, loc="upper center",
              bbox_to_anchor=(0.5, -0.14))
    finish(fig, reports_dir, "11_tender_by_city.png")

    print("BI layer complete: 11 charts saved to", reports_dir)


if __name__ == "__main__":
    main()
