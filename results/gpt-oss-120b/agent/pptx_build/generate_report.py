"""Generate a PowerPoint sales report from `sales.xlsx`.

The script performs the following steps:
1. Reads the Excel workbook (expected columns: Region, Units, UnitPrice).
2. Computes total units and total revenue per region.
3. Creates a PowerPoint presentation (`report.pptx`) with:
   - Title slide "Sales Report 2025"
   - One slide per region (North, South, East, West) containing bullet points
     for total units and total revenue (rounded to 2 decimals).
   - A final slide titled "Units by Region" with a clustered bar chart showing
     total units per region.

Dependencies: pandas, python-pptx.
"""

import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.dml.color import RGBColor

# Constants
EXCEL_FILE = "sales.xlsx"
OUTPUT_PPTX = "report.pptx"
REGIONS_ORDER = ["North", "South", "East", "West"]

def load_data():
    """Load Excel data and compute totals per region.

    Returns:
        dict: Mapping region -> {"units": int, "revenue": float}
    """
    df = pd.read_excel(EXCEL_FILE)
    # Ensure required columns exist
    required = {"Region", "Units", "UnitPrice"}
    if not required.issubset(df.columns):
        missing = required - set(df.columns)
        raise ValueError(f"Missing columns in {EXCEL_FILE}: {missing}")

    # Compute revenue per row
    df["Revenue"] = df["Units"] * df["UnitPrice"]
    summary = (
        df.groupby("Region")
        .agg({"Units": "sum", "Revenue": "sum"})
        .reset_index()
    )
    # Build dictionary preserving order defined in REGIONS_ORDER
    region_data = {}
    for region in REGIONS_ORDER:
        row = summary[summary["Region"] == region]
        if not row.empty:
            units = int(row["Units"].iloc[0])
            revenue = round(float(row["Revenue"].iloc[0]), 2)
        else:
            units = 0
            revenue = 0.0
        region_data[region] = {"units": units, "revenue": revenue}
    return region_data

def add_title_slide(prs):
    """Add a title slide with the report title."""
    title_slide_layout = prs.slide_layouts[0]  # Title slide layout
    slide = prs.slides.add_slide(title_slide_layout)
    title = slide.shapes.title
    subtitle = slide.placeholders[1]
    title.text = "Sales Report 2025"
    subtitle.text = ""

def add_region_slide(prs, region, data):
    """Add a slide for a specific region with bullet points.

    Args:
        prs: Presentation object.
        region: Region name string.
        data: Dict with keys 'units' and 'revenue'.
    """
    bullet_slide_layout = prs.slide_layouts[1]  # Title and Content layout
    slide = prs.slides.add_slide(bullet_slide_layout)
    slide.shapes.title.text = region

    # Content placeholder (usually the first body placeholder)
    body = slide.placeholders[1]
    tf = body.text_frame
    tf.clear()
    # First bullet: total units
    p_units = tf.add_paragraph()
    p_units.text = f"Total Units: {data['units']}"
    p_units.level = 0
    # Second bullet: total revenue
    p_rev = tf.add_paragraph()
    p_rev.text = f"Total Revenue: ${data['revenue']:.2f}"
    p_rev.level = 0

def add_units_chart_slide(prs, region_data):
    """Add a bar chart slide showing units per region."""
    chart_slide_layout = prs.slide_layouts[5]  # Title Only layout (or blank)
    slide = prs.slides.add_slide(chart_slide_layout)
    slide.shapes.title.text = "Units by Region"

    chart_data = CategoryChartData()
    chart_data.categories = list(region_data.keys())
    chart_data.add_series('Units', [region_data[r]["units"] for r in region_data])

    # Define chart position and size
    x, y, cx, cy = Inches(1), Inches(1.5), Inches(8), Inches(4.5)
    chart = slide.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED, x, y, cx, cy, chart_data
    ).chart
    # Optional: format chart axes
    value_axis = chart.value_axis
    value_axis.has_major_gridlines = True
    value_axis.major_gridlines.format.line.color.rgb = RGBColor(200, 200, 200)

def main():
    region_data = load_data()
    prs = Presentation()
    add_title_slide(prs)
    for region in REGIONS_ORDER:
        add_region_slide(prs, region, region_data[region])
    add_units_chart_slide(prs, region_data)
    prs.save(OUTPUT_PPTX)
    print(f"Report generated: {OUTPUT_PPTX}")


if __name__ == "__main__":
    main()

