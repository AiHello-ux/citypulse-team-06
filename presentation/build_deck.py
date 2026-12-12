"""Build the Part 2 (v2) capstone presentation deck.

Run the pipeline first (bronze -> silver -> gold -> bi), then:

    pip install python-pptx
    python presentation/build_deck.py

Writes ``presentation/City-Pulse-POS-Part2-Capstone.pptx`` (13 slides, 16:9),
reading KPI values from ``reports/gold_*.csv`` and embedding the BI charts.
"""

from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

BASE = Path(__file__).resolve().parent.parent
REPORTS = BASE / "reports"
OUT = BASE / "presentation" / "City-Pulse-POS-Part2-Capstone.pptx"

NAVY = RGBColor(0x12, 0x3B, 0x5C)
BLUE = RGBColor(0x2F, 0x66, 0x90)
LIGHT = RGBColor(0xEA, 0xF2, 0xFB)
ORANGE = RGBColor(0xC1, 0x7C, 0x3E)
GREY = RGBColor(0x33, 0x47, 0x5B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
SLIDE_NO = [0]


def money(x):
    return f"${float(x):,.2f}"


def gold(name):
    return pd.read_csv(REPORTS / name)


topline = gold("gold_executive_topline.csv").set_index("Metric")["Value"]
net_sales = float(topline["Net_Sales_USD"])


def add_slide(title, subtitle=None):
    SLIDE_NO[0] += 1
    slide = prs.slides.add_slide(BLANK)
    band = slide.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, Inches(1.05))
    band.fill.solid(); band.fill.fore_color.rgb = NAVY; band.line.fill.background()
    tf = band.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title; p.font.size = Pt(28); p.font.bold = True; p.font.color.rgb = WHITE
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    band.text_frame.margin_left = Inches(0.5)
    if subtitle:
        tx = slide.shapes.add_textbox(Inches(0.5), Inches(1.12), Inches(12.3), Inches(0.4))
        tf2 = tx.text_frame; tf2.word_wrap = True
        p2 = tf2.paragraphs[0]; p2.text = subtitle
        p2.font.size = Pt(14); p2.font.color.rgb = BLUE; p2.font.italic = True
    foot = slide.shapes.add_textbox(Inches(0.5), Inches(7.08), Inches(12.3), Inches(0.3))
    fp = foot.text_frame.paragraphs[0]
    fp.text = f"City Pulse POS — Part 2 (v2) Medallion Pipeline  |  Team 06  |  {SLIDE_NO[0]}"
    fp.font.size = Pt(10); fp.font.color.rgb = GREY
    return slide


def bullets(slide, items, left=0.5, top=1.7, width=12.3, height=5.2, size=17):
    tx = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tx.text_frame; tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if isinstance(item, tuple):
            p.text = item[0]
            run = p.add_run(); run.text = "  " + item[1]
            run.font.size = Pt(size); run.font.color.rgb = GREY
        else:
            p.text = item
        p.font.size = Pt(size); p.font.color.rgb = GREY; p.space_after = Pt(10)
        p.level = 0
    return tx


def note(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def add_chart(slide, filename, left, top, width):
    path = REPORTS / filename
    if path.exists():
        slide.shapes.add_picture(str(path), Inches(left), Inches(top), width=Inches(width))


def fit_chart(slide, filename, left, top, max_w, max_h):
    """Place a chart inside a box, preserving aspect ratio (centred)."""
    from PIL import Image
    path = REPORTS / filename
    if not path.exists():
        return
    with Image.open(path) as im:
        iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    slide.shapes.add_picture(str(path), Inches(left + (max_w - w) / 2),
                             Inches(top + (max_h - h) / 2),
                             width=Inches(w), height=Inches(h))


# ---------------------------------------------------------------- 1. Title
SLIDE_NO[0] += 1
slide = prs.slides.add_slide(BLANK)
band = slide.shapes.add_shape(1, Inches(0), Inches(0), prs.slide_width, prs.slide_height)
band.fill.solid(); band.fill.fore_color.rgb = NAVY; band.line.fill.background()
tx = slide.shapes.add_textbox(Inches(0.8), Inches(1.6), Inches(11.7), Inches(4.5))
tf = tx.text_frame; tf.word_wrap = True
p = tf.paragraphs[0]
p.text = "City Pulse POS"; p.font.size = Pt(54); p.font.bold = True; p.font.color.rgb = WHITE
p2 = tf.add_paragraph()
p2.text = "Part 2 (v2) — Medallion Pipeline: Bronze → Silver → Gold → BI"
p2.font.size = Pt(26); p2.font.color.rgb = RGBColor(0xBF, 0xD9, 0xEE)
p3 = tf.add_paragraph()
p3.text = ("In-Store Checkout & Terminal Analytics  •  Retail POS, 5 Indian cities, 2025\n"
           "Team 06 — Melvin (AU25UG034)  •  Aryan (AU25UG006)  •  "
           "Naidile (AU25UG038)  •  Gokul (AU25UG017)")
p3.font.size = Pt(16); p3.font.color.rgb = WHITE
p3.space_before = Pt(18)
note(slide, "Welcome. Part 2 rebuilds Part 1 as a reusable four-layer medallion "
            "pipeline: cleaning, enrichment, KPIs and charts, each layer saving "
            "its output for the next. We also prove the pipeline scales to the "
            "70,000-row file without changing a line of logic.")

# ------------------------------------------------- 2. Problem & what changed
s = add_slide("The business problem — and what v2 adds",
              "Dirty register exports hide true store performance; v1 cleaned once, v2 makes it a reusable pipeline")
bullets(s, [
    ("Register logs are messy:", "duplicate receipts from scanner double-taps, mixed date formats, "
     "typos in city names, text numbers, invalid promos, missing regions/registers/ratings."),
    ("Leadership needs answers:", "which cities, departments and SKUs earn; when sales peak; "
     "how much is lost to refunds/voids; whether speed, promos and tenders help."),
    ("v1 → v2:", "two scripts (clean + analysis) become four recipe scripts — bronze.py, "
     "silver.py, gold.py, bi.py — with CSV hand-offs and 11 chart images."),
    ("New in v2:", "feature enrichment in silver (month, weekend, promo tier, speed bucket, "
     "sales-lost) and a BI layer leadership can read at a glance."),
    ("Reuse test:", "the same scripts must run unchanged on a 70,000-row file with the same schema."),
])
note(s, "Emphasise reuse: each script is a recipe grounded in the raw schema, so the "
        "pipeline can be re-run on new exports, and later scheduled (cron/cloud job).")

# ------------------------------------------------------------- 3. Architecture
s = add_slide("Architecture — four layers, file hand-offs",
              "Each layer reads the previous layer's saved output; reports/ holds every gold CSV and chart PNG")
layers = [
    ("RAW", "data/raw_data.csv\n1,235 receipts", NAVY),
    ("BRONZE", "scripts/bronze.py\n→ data/bronze_data.csv\n(cleaning)", BLUE),
    ("SILVER", "scripts/silver.py\n→ data/silver_data.csv\n(enrichment)", BLUE),
    ("GOLD", "scripts/gold.py --city ALL\n→ reports/gold_*.csv\n(14 KPI tables)", RGBColor(0x5B, 0x8C, 0x5A)),
    ("BI", "scripts/bi.py\n→ reports/01–11_*.png\n(11 charts)", ORANGE),
]
x = 0.45
for name, desc, colour in layers:
    shp = s.shapes.add_shape(1, Inches(x), Inches(2.0), Inches(2.32), Inches(1.9))
    shp.fill.solid(); shp.fill.fore_color.rgb = colour; shp.line.fill.background()
    tf = shp.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = name; p.font.size = Pt(20); p.font.bold = True
    p.font.color.rgb = WHITE; p.alignment = PP_ALIGN.CENTER
    p2 = tf.add_paragraph(); p2.text = desc; p2.font.size = Pt(12.5)
    p2.font.color.rgb = WHITE; p2.alignment = PP_ALIGN.CENTER
    if x < 11:
        arr = s.shapes.add_textbox(Inches(x + 2.32), Inches(2.7), Inches(0.35), Inches(0.4))
        ap = arr.text_frame.paragraphs[0]; ap.text = "›"; ap.font.size = Pt(28)
        ap.font.bold = True; ap.font.color.rgb = GREY; ap.alignment = PP_ALIGN.CENTER
    x += 2.62
bullets(s, [
    ("Scale check:", "bronze.py --input scale_check/raw_data_70k.csv changes only the first read — "
     "every later layer is untouched."),
    ("CLI:", "gold.py --city ALL|Mumbai|Pune|Bengaluru|Delhi|Hyderabad re-scopes every KPI table."),
], top=4.35, height=2.2)
note(s, "Walk left to right. Bronze writes 1,119 clean rows; silver enriches to 25 columns; "
        "gold writes 14 summary CSVs; BI turns them into 11 PNGs.")

# ------------------------------------------------------------------ 4. Bronze
s = add_slide("Bronze — cleaning 1,235 receipts to 1,119 valid rows",
              "bronze.py implements all 10 cleaning objectives; audit printed on every run")
bullets(s, [
    ("Deduplication:", "−29 exact duplicates; duplicate Receipt_IDs resolved keeping the first valid receipt (−5)."),
    ("Dates:", "mixed formats parsed day-first; −51 rows with null/invalid dates (e.g. 2025-02-30)."),
    ("Text:", "19 city variants → 5 canonical cities; tender codes (CC/DC/Wallet) standardised; Title Case shifts/departments."),
    ("Numbers & promos:", "‘two/three’ → 2/3, $ and ‘sec’ stripped; promos normalised to 0.00–0.80 (145 reset/filled)."),
    ("Imputation (domain rules):", "region from city, missing register → MOBILE-POS, shift → Afternoon, "
     "price ≤ 0 → SKU median, rating → department median (22 fixed), negative checkout → median (19)."),
    ("Quarantine:", "−31 rows with Units_Sold outside 1–100. Result: 0 nulls, unique Receipt_IDs."),
], width=7.2)
tx = s.shapes.add_textbox(Inches(8.0), Inches(1.85), Inches(4.8), Inches(4.6))
tf = tx.text_frame; tf.word_wrap = True
for i, (lab, val) in enumerate([("Raw rows", "1,235"), ("Exact dupes removed", "−29"),
                                ("Invalid dates removed", "−51"), ("Invalid units removed", "−31"),
                                ("Duplicate receipts", "−5"), ("Bronze rows", "1,119"),
                                ("Nulls remaining", "0")]):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.text = f"{lab}:  "; p.font.size = Pt(17); p.font.color.rgb = GREY
    r = p.add_run(); r.text = val; r.font.size = Pt(19); r.font.bold = True; r.font.color.rgb = NAVY
    p.space_after = Pt(8)
note(s, "Audit order: exact dedup, date filter, unit filter, then duplicate-Receipt_ID resolution "
        "on the surviving valid rows. 116 of 1,235 rows (9.4%) are quarantined, never silently repaired.")

# ------------------------------------------------------------------- 5. Silver
s = add_slide("Silver — enrichment that makes BI possible",
              "silver.py adds 10 features (15 → 25 columns); monetary values rounded to 2 decimals")
bullets(s, [
    ("Sales:", "Gross_Sales = Units × Price;  Net_Sales = Gross × (1 − Promo);  Promo_Amount = Gross − Net."),
    ("Calendar (data augmentation):", "Txn_Month (YYYY-MM) enables month-on-month growth; "
     "Txn_DayOfWeek + Is_Weekend enable day/weekend analysis — derived from the existing date, nothing synthetic."),
    ("Behaviour buckets:", "Promo_Tier (Full Price / Low / Medium / Deep) and Checkout_Speed_Bucket "
     "(≤30s … >120s) turn raw numbers into decision segments."),
    ("Operations flags:", "Is_Mobile_POS for handheld terminals; Sales_Lost = gross value on "
     "Refunded/Voided receipts, 0 otherwise."),
    ("Verified:", "1,119 rows × 25 columns, zero nulls asserted before export."),
], width=7.4)
tx = s.shapes.add_textbox(Inches(8.3), Inches(1.9), Inches(4.5), Inches(4.4))
tf = tx.text_frame; tf.word_wrap = True
for i, txt in enumerate([
        "Gross / Net / Promo $", "Txn_Month → MoM growth", "Is_Weekend",
        "Promo_Tier (4)", "Checkout_Speed_Bucket (4)", "Is_Mobile_POS",
        "Sales_Lost"]):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.text = "▸  " + txt; p.font.size = Pt(17); p.font.color.rgb = BLUE; p.space_after = Pt(8)
note(s, "Key teaching point: the date already existed in bronze; silver augments it (month, weekday, "
        "weekend) so gold can compute MoM growth and BI can chart monthly/day patterns. "
        "Enrichment is deterministic and reproducible.")

# ------------------------------------------------------------------ 6. Topline
s = add_slide("Gold topline — the chain in six numbers",
              "Settled receipts only (914 of 1,119 cleaned receipts, 81.7%)")
cards = [
    ("Settled Receipts", f"{int(topline['Total_Settled_Receipts']):,}"),
    ("Units Sold", f"{int(topline['Total_Units_Sold']):,}"),
    ("Gross Sales", money(topline["Gross_Sales_USD"])),
    ("Promo Discount", money(topline["Total_Promo_Discount_USD"])),
    ("Net Sales", money(topline["Net_Sales_USD"])),
    ("Avg Basket Value", money(topline["Average_Basket_Value_USD"])),
]
for i, (lab, val) in enumerate(cards):
    cx, cy = 0.7 + (i % 3) * 4.15, 1.95 + (i // 3) * 2.05
    shp = s.shapes.add_shape(1, Inches(cx), Inches(cy), Inches(3.7), Inches(1.65))
    shp.fill.solid(); shp.fill.fore_color.rgb = LIGHT
    shp.line.color.rgb = BLUE; shp.line.width = Pt(1.5)
    tf = shp.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = lab; p.font.size = Pt(16); p.font.color.rgb = GREY
    p.alignment = PP_ALIGN.CENTER
    p2 = tf.add_paragraph(); p2.text = val; p2.font.size = Pt(27); p2.font.bold = True
    p2.font.color.rgb = NAVY; p2.alignment = PP_ALIGN.CENTER
bullets(s, [("Reading:", "promotions cost $23,313.56 (7.3% of gross) to produce $295,301.62 net sales "
                         "at $323.09 per settled basket.")], top=6.15, height=0.8, size=15)
note(s, "This is chart 01_kpi_summary.png. All sales KPIs in gold use Settled receipts only; "
        "the status audit and speed/rating analysis use all receipts, per the brief.")

# --------------------------------------------------------------------- 7. City
city = gold("gold_city_leaderboard.csv").sort_values("Net_Sales", ascending=False)
top_city, second = city.iloc[0], city.iloc[1]
s = add_slide("Where the money comes from — cities",
              "Bengaluru leads on basket value, Mumbai on receipt count")
add_chart(s, "02_city_sales.png", 0.55, 1.75, 8.1)
bullets(s, [
    (f"{top_city['Store_City']} #1:", f"{money(top_city['Net_Sales'])} ({top_city['Sales_Share_Pct']:.1f}%), "
     f"ABV {money(top_city['ABV'])} on {int(top_city['Receipt_Count'])} receipts."),
    (f"{second['Store_City']} #2:", f"{money(second['Net_Sales'])} ({second['Sales_Share_Pct']:.1f}%) — "
     "more receipts (258) but smaller baskets."),
    ("Implication:", "grow Mumbai basket size toward Bengaluru's $355, rather than chasing only footfall."),
], left=8.85, top=1.95, width=4.1, size=15)
note(s, "West region (Mumbai+Pune) is the largest region overall. City leaderboard is "
        "gold_city_leaderboard.csv; chart is 02_city_sales.png with share labels.")

# --------------------------------------------------------------- 8. Dept & SKUs
s = add_slide("Departments & top SKUs — Electronics carries the chain",
              "One department is 59% of net sales; one SKU alone is 30%")
add_chart(s, "03_department_sales.png", 0.45, 1.8, 6.15)
add_chart(s, "04_top5_skus.png", 6.85, 1.8, 6.15)
bullets(s, [
    ("Electronics:", "$174,357.74 net sales (59.0%);  Home Goods second at $60,193.86 (20.4%)."),
    ("POS-EL-102:", "$89,173.65 — the single best SKU, ahead of POS-EL-101 ($44,087.11)."),
    ("Risk:", "concentration — protect Electronics availability/pricing; grow Apparel & Home Goods baskets."),
], top=5.75, height=1.3, size=15)
note(s, "Department table and top-5 SKU table are separate gold CSVs. Fresh Produce is only "
        "2.6% of net sales despite 160 settled receipts (low basket value).")

# ------------------------------------------------------------------ 9. Monthly
monthly = gold("gold_monthly_trend.csv")
peak = monthly.loc[monthly["Net_Sales"].idxmax()]
trough = monthly.loc[monthly["Net_Sales"].idxmin()]
s = add_slide("When sales move — monthly trend & MoM growth",
              "Silver's Txn_Month feature makes month-on-month growth possible")
fit_chart(s, "05_monthly_trend.png", 0.8, 1.65, 11.7, 4.2)
bullets(s, [
    (f"Peak {peak['Txn_Month']}:", f"{money(peak['Net_Sales'])}.   "
     f"Trough {trough['Txn_Month']}: {money(trough['Net_Sales'])} (−46.5% MoM) — investigate the July drop."),
    ("Rebound:", "December closes +43.9% MoM at $30,537.96; growth is volatile, not a steady climb."),
], top=6.05, height=1.0, size=15)
note(s, "MoM growth is pct_change on monthly settled net sales (part of gold objective 4). "
        "Volatility argues for investigating July (stock-outs? closures?) before forecasting.")

# ------------------------------------------------------------- 10. Day & shifts
s = add_slide("When stores perform — day, shift & registers",
              "Saturday evenings and POS-06 are the strongest combinations")
fit_chart(s, "06_day_and_shift.png", 0.8, 1.65, 11.7, 4.2)
bullets(s, [
    ("Saturday:", "$51,830.66 with the highest ABV ($378.33);  Evening shift leads at $94,462.36."),
    ("Registers:", "POS-08 handles most settled receipts (116); POS-06 earns most ($42,920.59); "
     "MOBILE-POS: 49 receipts, $24,098.30. Median checkout is 50s on every register."),
], top=6.05, height=1.0, size=15)
note(s, "Day-of-week uses Monday-Sunday order; shift comparison covers Morning/Afternoon/Evening/"
        "Weekend-Peak. Register chart (07) shows the flat 50-second median line.")

# ------------------------------------------------------- 11. Risk & experience
s = add_slide("Risk & customer experience — refunds, voids, speed",
              "18.3% of receipts never settle; faster checkouts rate higher")
add_chart(s, "08_receipt_status.png", 0.45, 1.8, 6.15)
add_chart(s, "09_speed_vs_rating.png", 6.85, 1.8, 6.15)
bullets(s, [
    ("Status loss:", "$76,665.08 gross on Refunded/Voided receipts (Refunded $47,260.94 + Voided $29,404.14) "
     "— 18.8% of gross across all cleaned receipts. Electronics loses most."),
    ("Speed ↔ rating:", "Pearson r = −0.68; mean rating falls 4.60 (≤30s) → 3.54 (>120s). "
     "Correlation, not proof of causation."),
], top=5.75, height=1.3, size=15)
note(s, "Sales_Lost in silver sums exactly to the gold status audit. Hold receipts (3.9%) are "
        "excluded from sales KPIs but counted in the audit. Speed chart title carries the correlation.")

# ------------------------------------------------------------ 12. Promo & tender
s = add_slide("Promos & payments — depth is not the answer",
              "Shallow discounts win baskets; UPI is the leading tender everywhere")
add_chart(s, "10_promo_tier.png", 0.45, 1.8, 6.15)
add_chart(s, "11_tender_by_city.png", 6.85, 1.8, 6.15)
bullets(s, [
    ("Promo tiers:", "1%–10% gives the best basket ($347.04); >20% deep discounts give the worst ($210.35) "
     "despite 2.79 units/basket. 11%–20% maximises units (2.92)."),
    ("Tender:", "UPI leads (298 receipts, 27.7% of net sales), then Credit Card (25.9%). "
     "Fix the 29 ‘Unknown’ tenders at source."),
], top=5.75, height=1.3, size=15)
note(s, "Promo elasticity uses silver Promo_Tier on settled receipts. Tender-by-city is a normalised "
        "crosstab: UPI share ranges from 28.7% (Mumbai) to 37.9% (Hyderabad).")

# --------------------------------------------------------- 13. Scale & next steps
s = add_slide("Proof it scales — and what we run next",
              "Same recipes, 70,000-row file, only the first read changed")
bullets(s, [
    ("Scale audit:", "70,000 raw → 68,325 exact-deduped → 65,232 valid dates → 62,931 valid units "
     "→ 62,599 unique receipts; 0 nulls; silver 62,599 × 25."),
    ("Scale outputs:", "gold topline recomputed (43,798 settled receipts; $19,844,439.50 net sales) "
     "and all 11 BI charts regenerated — no code changes."),
    ("Run it:", "bash setup.sh  →  python scripts/bronze.py  →  silver.py  →  "
     "gold.py --city ALL  →  bi.py  (all outputs under data/ and reports/)."),
    ("Next steps:", "schedule the pipeline (cron/cloud job with a file log), add pytest data-quality "
     "tests per cleaning rule, investigate the July dip and Electronics refund loss, "
     "remove Unknown tenders at the register."),
    ("Thank you — questions?", "Code, gold CSVs and charts: data/bronze_data.csv, data/silver_data.csv, reports/."),
], size=16)
note(s, "Scale-check commands used --input/--output/--reports-dir pointing at a scratch folder so the "
        "submitted 1,235-row outputs stay untouched. This is the pipeline-reuse test from the brief: "
        "identical schema in, identical layer contracts out.")

assert SLIDE_NO[0] == 13, SLIDE_NO[0]
prs.save(OUT)
print(f"Saved {OUT} ({SLIDE_NO[0]} slides, {OUT.stat().st_size:,} bytes)")
