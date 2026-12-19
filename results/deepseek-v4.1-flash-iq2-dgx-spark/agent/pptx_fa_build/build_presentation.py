from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE


SLIDE_W = 13.333
SLIDE_H = 7.5

DARK = RGBColor.from_string("0B1F33")
DARK_SOFT = RGBColor.from_string("1A3A4F")
WHITE = RGBColor.from_string("FFFFFF")
OFF_WHITE = RGBColor.from_string("F7F9FC")
LIGHT_BLUE = RGBColor.from_string("B9D6E5")
MUTED = RGBColor.from_string("6B7C8F")
ACCENT = RGBColor.from_string("D4A54A")
TEAL = RGBColor.from_string("2A7A8C")
BORDER = RGBColor.from_string("D9E2EA")
SHADOW = RGBColor.from_string("E3EBF3")


def set_rtl(paragraph):
    p_pr = paragraph._p.get_or_add_pPr()
    p_pr.set("rtl", "1")


def add_text(
    slide,
    text,
    x,
    y,
    w,
    h,
    size,
    color,
    bold=False,
    align=PP_ALIGN.RIGHT,
    font="Tahoma",
    vertical_anchor=MSO_ANCHOR.TOP,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = vertical_anchor

    paragraph = tf.paragraphs[0]
    paragraph.text = text
    paragraph.alignment = align
    set_rtl(paragraph)
    paragraph.space_after = Pt(0)

    run = paragraph.runs[0]
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def add_card(slide, x, y, w, h, fill=WHITE, border=BORDER):
    shadow = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x + 0.06),
        Inches(y + 0.08),
        Inches(w),
        Inches(h),
    )
    shadow.fill.solid()
    shadow.fill.fore_color.rgb = SHADOW
    shadow.line.width = Pt(0.5)
    shadow.line.color.rgb = SHADOW

    card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x),
        Inches(y),
        Inches(w),
        Inches(h),
    )
    card.fill.solid()
    card.fill.fore_color.rgb = fill
    card.line.width = Pt(1)
    card.line.color.rgb = border
    return card


def add_number_badge(slide, number, x, y, diameter):
    badge = slide.shapes.add_shape(
        MSO_SHAPE.OVAL,
        Inches(x),
        Inches(y),
        Inches(diameter),
        Inches(diameter),
    )
    badge.fill.solid()
    badge.fill.fore_color.rgb = ACCENT
    badge.line.width = Pt(1)
    badge.line.color.rgb = ACCENT
    add_text(
        slide,
        number,
        x,
        y,
        diameter,
        diameter,
        20,
        WHITE,
        bold=True,
        align=PP_ALIGN.CENTER,
        vertical_anchor=MSO_ANCHOR.MIDDLE,
    )


def add_accent_line(slide, x, y, w, h=0.05, color=ACCENT):
    line = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(x),
        Inches(y),
        Inches(w),
        Inches(h),
    )
    line.fill.solid()
    line.fill.fore_color.rgb = color
    line.line.width = Pt(0)
    line.line.color.rgb = color
    return line


prs = Presentation()
prs.slide_width = Inches(SLIDE_W)
prs.slide_height = Inches(SLIDE_H)
prs.core_properties.title = "گزارش پروژه آریا"
prs.core_properties.author = "گزارش پروژه آریا"


# Slide 1: title
slide1 = prs.slides.add_slide(prs.slide_layouts[6])
slide1.background.fill.solid()
slide1.background.fill.fore_color.rgb = DARK

large_circle = slide1.shapes.add_shape(
    MSO_SHAPE.OVAL, Inches(-1.8), Inches(-1.8), Inches(5.6), Inches(5.6)
)
large_circle.fill.solid()
large_circle.fill.fore_color.rgb = DARK_SOFT
large_circle.line.width = Pt(0)
large_circle.line.color.rgb = DARK_SOFT

small_circle = slide1.shapes.add_shape(
    MSO_SHAPE.OVAL, Inches(0.8), Inches(5.4), Inches(1.2), Inches(1.2)
)
small_circle.fill.solid()
small_circle.fill.fore_color.rgb = ACCENT
small_circle.line.width = Pt(0)
small_circle.line.color.rgb = ACCENT

add_text(slide1, "ارائه مدیریتی", 8.8, 1.55, 4.0, 0.35, 14, ACCENT, bold=True)
add_text(slide1, "گزارش پروژه آریا", 5.0, 2.25, 8.0, 1.3, 48, WHITE, bold=True)
add_accent_line(slide1, 9.0, 3.62, 3.9, 0.05)
add_text(
    slide1,
    "خلاصه وضعیت، اهداف و زمان‌بندی پروژه",
    5.0,
    3.78,
    8.0,
    0.55,
    20,
    LIGHT_BLUE,
)
add_text(slide1, "پروژه آریا", 8.9, 6.75, 3.9, 0.3, 12, LIGHT_BLUE)


# Slide 2: goals
slide2 = prs.slides.add_slide(prs.slide_layouts[6])
slide2.background.fill.solid()
slide2.background.fill.fore_color.rgb = OFF_WHITE

add_accent_line(slide2, 0.0, 0.0, SLIDE_W, 0.07)
add_text(slide2, "اهداف", 8.2, 0.65, 4.4, 0.75, 32, DARK, bold=True)
add_accent_line(slide2, 9.2, 1.38, 3.4, 0.05, TEAL)
add_text(slide2, "سه هدف اصلی پروژه", 7.4, 1.55, 5.2, 0.35, 14, MUTED)

goals = [
    ("۱", "تکمیل زیرساخت فنی و پایدار پروژه"),
    ("۲", "بهبود تجربه کاربری و کیفیت خدمات"),
    ("۳", "آزمون، راه‌اندازی و آماده‌سازی برای انتشار"),
]

for index, (number, goal) in enumerate(goals):
    y = 2.05 + index * 1.50
    add_card(slide2, 0.8, y, 11.7, 1.25)
    add_number_badge(slide2, number, 11.72, y + 0.32, 0.6)
    add_text(
        slide2,
        goal,
        1.1,
        y + 0.18,
        10.45,
        0.9,
        18,
        DARK,
        bold=True,
        vertical_anchor=MSO_ANCHOR.MIDDLE,
    )

add_text(slide2, "پروژه آریا", 8.9, 6.82, 3.9, 0.3, 12, MUTED)


# Slide 3: timeline
slide3 = prs.slides.add_slide(prs.slide_layouts[6])
slide3.background.fill.solid()
slide3.background.fill.fore_color.rgb = OFF_WHITE

add_accent_line(slide3, 0.0, 0.0, SLIDE_W, 0.07)
add_text(slide3, "زمان‌بندی", 8.2, 0.65, 4.4, 0.75, 32, DARK, bold=True)
add_accent_line(slide3, 9.2, 1.38, 3.4, 0.05, TEAL)
add_text(slide3, "مراحل اجرای پروژه", 7.4, 1.55, 5.2, 0.35, 14, MUTED)

stages = [
    ("۱", "برنامه‌ریزی و تحلیل نیازها", "هفته‌های ۱ تا ۲"),
    ("۲", "طراحی و توسعه", "هفته‌های ۳ تا ۶"),
    ("۳", "آزمون، بازبینی و راه‌اندازی", "هفته‌های ۷ تا ۸"),
]

for index, (number, stage, timing) in enumerate(stages):
    y = 2.05 + index * 1.50
    add_card(slide3, 0.8, y, 11.7, 1.30)
    add_number_badge(slide3, number, 11.72, y + 0.35, 0.6)
    add_text(
        slide3,
        stage,
        1.1,
        y + 0.18,
        10.45,
        0.55,
        17,
        DARK,
        bold=True,
    )
    add_text(
        slide3,
        timing,
        1.1,
        y + 0.78,
        10.45,
        0.32,
        13,
        TEAL,
    )

add_text(slide3, "مدت کلی: ۸ هفته", 8.9, 6.82, 3.9, 0.3, 12, MUTED)


prs.save("ارائه.pptx")
