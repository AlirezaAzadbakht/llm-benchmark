from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

OUTPUT = "ارائه.pptx"
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
NAVY, PANEL = RGBColor(15, 28, 48), RGBColor(25, 43, 67)
TEAL, WHITE, MUTED = RGBColor(48, 211, 188), RGBColor(247, 249, 252), RGBColor(177, 191, 207)


def box(slide, x, y, w, h, color, shape=MSO_SHAPE.RECTANGLE, rounded=False):
    item = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else shape,
                                  Inches(x), Inches(y), Inches(w), Inches(h))
    item.fill.solid()
    item.fill.fore_color.rgb = color
    item.line.fill.background()
    if rounded:
        item.adjustments[0] = 0.12
    return item


def text(slide, value, x, y, w, h, size, color=WHITE, bold=False,
         align=PP_ALIGN.RIGHT):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(0.03)
    frame.margin_top = frame.margin_bottom = Inches(0.02)
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph._p.get_or_add_pPr().set("rtl", "1")
    run = paragraph.add_run()
    run.text = value
    run.font.name = "Noto Sans Arabic"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run._r.get_or_add_rPr().set("lang", "fa-IR")
    run._r.get_or_add_rPr().set("rtl", "1")
    return shape


def slide_base():
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = NAVY
    return slide


def header(slide, title, number):
    text(slide, title, 1, 0.55, 11.3, 0.72, 30, WHITE, True)
    box(slide, 11.72, 1.43, 0.58, 0.055, TEAL)
    text(slide, "پروژه آریا", 1, 6.92, 4.5, 0.28, 11, MUTED)
    text(slide, number, 11.5, 6.92, 0.8, 0.28, 11, MUTED)


slide = slide_base()
box(slide, 0, 0, 0.16, 7.5, TEAL)
box(slide, 10.4, 0, 2.933, 7.5, PANEL)
box(slide, 10.94, 1.25, 1.32, 1.32, TEAL, MSO_SHAPE.OVAL)
box(slide, 11.3, 1.61, 0.6, 0.6, NAVY, MSO_SHAPE.OVAL)
text(slide, "گزارش پروژه آریا", 1.05, 2.55, 8.7, 1.05, 38, WHITE, True)
box(slide, 1.08, 3.86, 1.1, 0.07, TEAL)
text(slide, "نگاهی به اهداف و مسیر اجرای پروژه", 1.05, 4.18, 8.6, 0.6, 19, MUTED)
text(slide, "گزارش اجرایی", 1.05, 6.35, 3, 0.35, 13, TEAL, True)

slide = slide_base()
header(slide, "اهداف", "۰۲")
objectives = [
    ("۰۱", "شناخت نیازها", "بررسی وضعیت موجود و شناسایی نیازهای اصلی پروژه"),
    ("۰۲", "طراحی راهکار", "تدوین راهکاری کاربردی و متناسب با اولویت‌ها"),
    ("۰۳", "ارزیابی نتایج", "سنجش دستاوردها و بهبود کیفیت اجرای پروژه"),
]
for index, (number, title, detail) in enumerate(objectives):
    x = 8.73 - index * 3.88
    box(slide, x, 2.05, 3.55, 3.85, PANEL, rounded=True)
    text(slide, number, x + 2.35, 2.38, 0.82, 0.58, 18, TEAL, True)
    box(slide, x + 2.88, 2.58, 0.34, 0.035, TEAL)
    text(slide, title, x + 0.35, 3.15, 2.85, 0.55, 20, WHITE, True)
    text(slide, detail, x + 0.35, 3.9, 2.85, 1.2, 14, MUTED)

slide = slide_base()
header(slide, "زمان‌بندی", "۰۳")
text(slide, "مسیر پیشنهادی اجرا در سه مرحله", 1, 1.65, 11.3, 0.48, 16, MUTED)
box(slide, 2.55, 3.17, 8.25, 0.045, RGBColor(60, 83, 108))
stages = [
    ("۰۱", "شناخت و برنامه‌ریزی", "هفتهٔ ۱ تا ۲"),
    ("۰۲", "طراحی و اجرا", "هفتهٔ ۳ تا ۶"),
    ("۰۳", "ارزیابی و تحویل", "هفتهٔ ۷ تا ۸"),
]
for index, (number, title, period) in enumerate(stages):
    x = 9.45 - index * 3.78
    box(slide, x + 0.92, 2.83, 0.72, 0.72, TEAL, MSO_SHAPE.OVAL)
    text(slide, number, x + 0.92, 2.84, 0.72, 0.68, 14, NAVY, True, PP_ALIGN.CENTER)
    text(slide, title, x, 3.92, 2.55, 0.75, 17, WHITE, True, PP_ALIGN.CENTER)
    text(slide, period, x, 4.78, 2.55, 0.5, 14, MUTED, align=PP_ALIGN.CENTER)

prs.save(OUTPUT)
