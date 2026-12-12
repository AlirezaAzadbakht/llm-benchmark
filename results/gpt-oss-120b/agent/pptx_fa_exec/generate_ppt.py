"""Generate a four‑slide management report PowerPoint.

The script reads Persian sales data from ``فروش_سالانه.xlsx`` located in the
same directory, computes total sales for the year ۱۴۰۳ and its growth versus
۱۴۰۲, and creates a chart of sales by province for ۱۴۰۳.

All text is Persian, right‑aligned (RTL) and each slide follows the requested
titles:

1. خلاصه مدیریتی
2. شاخص‌های کلیدی
3. نمودار فروش
4. پیشنهادها

The resulting file is saved as ``گزارش_مدیریتی.pptx``.
"""

from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE

DATA_FILE = Path("فروش_سالانه.xlsx")
OUTPUT_FILE = Path("گزارش_مدیریتی.pptx")

# ---------------------------------------------------------------------------
# Load data and compute metrics
# ---------------------------------------------------------------------------
df = pd.read_excel(DATA_FILE)

# Years are stored as Persian numerals strings.
YEAR_1402 = "۱۴۰۲"
YEAR_1403 = "۱۴۰۳"

total_1403 = df.loc[df["سال"] == YEAR_1403, "مبلغ (میلیون ریال)"].sum()
total_1402 = df.loc[df["سال"] == YEAR_1402, "مبلغ (میلیون ریال)"].sum()

# Growth percentage with one decimal place.
growth_pct = (
    (total_1403 - total_1402) / total_1402 * 100 if total_1402 != 0 else 0
)
growth_pct_str = f"{growth_pct:.1f}٪"

# Aggregate sales by province for ۱۴۰۳.
df_1403 = df[df["سال"] == YEAR_1403]
province_sales = (
    df_1403.groupby("استان")["مبلغ (میلیون ریال)"].sum().sort_values(ascending=False)
)

# ---------------------------------------------------------------------------
# Helper to add a right‑to‑left paragraph block
# ---------------------------------------------------------------------------
def add_rtl_paragraph(text_frame, text, bullet=False):
    p = text_frame.add_paragraph()
    p.text = text
    p.font.size = Pt(14)
    p.alignment = PP_ALIGN.RIGHT
    if bullet:
        p.level = 0
        p.space_before = Pt(5)
        p.space_after = Pt(5)

# ---------------------------------------------------------------------------
# Build presentation
# ---------------------------------------------------------------------------
prs = Presentation()

# 1. خلاصه مدیریتی – two bullet points (placeholder content)
slide1 = prs.slides.add_slide(prs.slide_layouts[5])  # Title only layout
title1 = slide1.shapes.title
title1.text = "خلاصه مدیریتی"
tf1 = slide1.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(9), Inches(4)).text_frame
add_rtl_paragraph(tf1, "• فروش کل سال ۱۴۰۳ افزایش قابل توجهی داشته است.")
add_rtl_paragraph(tf1, "• بازارهای استان‌های کلیدی همچنان رشد مثبتی نشان می‌دهند.")

# 2. شاخص‌های کلیدی – total and growth
slide2 = prs.slides.add_slide(prs.slide_layouts[5])
title2 = slide2.shapes.title
title2.text = "شاخص‌های کلیدی"
tf2 = slide2.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(9), Inches(4)).text_frame
add_rtl_paragraph(tf2, f"مجموع فروش سال ۱۴۰۳: {int(total_1403)} میلیون ریال")
add_rtl_paragraph(tf2, f"درصد رشد نسبت به ۱۴۰۲: {growth_pct_str}")

# 3. نمودار فروش – column chart by province
slide3 = prs.slides.add_slide(prs.slide_layouts[5])
title3 = slide3.shapes.title
title3.text = "نمودار فروش"

chart_data = CategoryChartData()
chart_data.categories = list(province_sales.index)
chart_data.add_series("مبلغ (میلیون ریال)", list(province_sales.values))

# Add chart (5cm x 4cm) positioned centrally.
chart_placeholder = slide3.shapes.add_chart(
    XL_CHART_TYPE.COLUMN_CLUSTERED,
    Inches(1), Inches(1.5), Inches(8), Inches(4.5),
    chart_data,
).chart

# Ensure chart title (optional) is hidden – we already have slide title.
chart_placeholder.has_title = False

# 4. پیشنهادها – two bullet points (placeholder content)
slide4 = prs.slides.add_slide(prs.slide_layouts[5])
title4 = slide4.shapes.title
title4.text = "پیشنهادها"
tf4 = slide4.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(9), Inches(4)).text_frame
add_rtl_paragraph(tf4, "• سرمایه‌گذاری در استان‌های با رشد بالا.")
add_rtl_paragraph(tf4, "• گسترش خط محصولات پسته و فرش.")

# Save presentation
prs.save(OUTPUT_FILE)

print(f"Presentation saved to {OUTPUT_FILE}")

