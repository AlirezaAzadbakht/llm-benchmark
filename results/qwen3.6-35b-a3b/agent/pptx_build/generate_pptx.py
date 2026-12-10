import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.chart.data import CategoryChartData

df = pd.read_excel("sales.xlsx")

regions_order = ["North", "South", "East", "West"]
agg_data = {}
for r in regions_order:
    mask = df["Region"] == r
    agg_data[r] = {
        "total_units": int(df.loc[mask, "Units"].sum()),
        "total_revenue": round((df.loc[mask, "Units"] * df.loc[mask, "UnitPrice"]).sum(), 2)
    }

prs = Presentation()

# Slide 1: Title slide
slide = prs.slides.add_slide(prs.slide_layouts[0])
slide.shapes.title.text = "Sales Report 2025"

# Slides 2-5: Region detail slides
for region in regions_order:
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = region
    body = slide.placeholders[1]
    tf = body.text_frame
    tf.clear()
    for label, value in [("Total Units", agg_data[region]["total_units"]),
                         ("Total Revenue", "$" + format(agg_data[region]["total_revenue"], ",.2f"))]:
        p = tf.add_paragraph()
        p.text = label + ": " + str(value)
        p.font.size = Pt(36)

# Slide 6: Bar chart
slide = prs.slides.add_slide(prs.slide_layouts[5])
slide.shapes.title.text = "Units by Region"
chart_data = CategoryChartData()
chart_data.categories = regions_order
chart_data.add_series("Units", [agg_data[r]["total_units"] for r in regions_order])
chart_frame = slide.shapes.add_chart(
    XL_CHART_TYPE.COLUMN_CLUSTERED,
    Inches(1), Inches(1.5), Inches(10), Inches(5), chart_data)
chart = chart_frame.chart
plot = chart.plots[0]
series = plot.series[0]
for i in range(len(regions_order)):
    point = series.points[i]
    point.format.fill.solid()
    point.format.fill.fore_color.rgb = RGBColor(0x44, 0x72, 0xC5)

prs.save("report.pptx")
print("Done! report.pptx created.")
