# -*- coding: utf-8 -*-
import openpyxl, collections
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn

FA = str.maketrans('0123456789,%.', '۰۱۲۳۴۵۶۷۸۹٬٪٫')
def fa(s):
    return str(s).translate(FA)

wb = openpyxl.load_workbook('فروش_سالانه.xlsx')
ws = wb.active
tot = collections.Counter(); prov = collections.Counter(); prod = collections.Counter()
for y, p, c, v in list(ws.iter_rows(values_only=True))[1:]:
    tot[y] += v
    if y == '۱۴۰۳':
        prov[p] += v; prod[c] += v
total_1403 = tot['۱۴۰۳']; total_1402 = tot['۱۴۰۲']
growth = (total_1403 - total_1402) / total_1402 * 100
top_prov = prov.most_common()
top_prod = prod.most_common()

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
blank = prs.slide_layouts[6]
FONT = 'B Nazanin'

def rtl(p, align=PP_ALIGN.RIGHT):
    pPr = p._p.get_or_add_pPr()
    pPr.set('rtl', '1')
    p.alignment = align

def style(run, size=18, bold=False, color=RGBColor(0x1F, 0x33, 0x46)):
    run.font.size = Pt(size); run.font.bold = bold
    run.font.name = FONT; run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    for tag in ('latin', 'ea', 'cs'):
        el = rPr.find(qn('a:' + tag))
        if el is None:
            el = rPr.makeelement(qn('a:' + tag), {}); rPr.append(el)
        el.set('typeface', FONT)
    if rPr.find(qn('a:cs')) is not None:
        rPr.find(qn('a:cs')).set('typeface', FONT)

def add_slide(title):
    s = prs.slides.add_slide(blank)
    tb = s.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12.1), Inches(0.9))
    p = tb.text_frame.paragraphs[0]
    rtl(p)
    style(p.add_run(), 32, True)
    p.runs[0].text = title
    return s

def add_bullets(slide, items, top=1.5, left=0.7, width=11.9, height=5.2, size=20):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        rtl(p)
        p.space_after = Pt(14)
        style(p.add_run(), size)
        p.runs[0].text = '• ' + it
    return tb

# 1
s1 = add_slide('خلاصه مدیریتی')
add_bullets(s1, [
    'مجموع فروش سال ۱۴۰۳ به ' + fa(f'{total_1403:,}').replace('٬','٬') + ' میلیون ریال رسید که نسبت به سال ۱۴۰۲ معادل ' + fa(f'{total_1402:,}') + ' میلیون ریال، رشد ' + fa(f'{growth:.1f}') + ' درصدی را نشان می‌دهد.',
    'استان گیلان با ' + fa(f'{top_prov[0][1]:,}') + ' میلیون ریال در صدر استان‌های فروش‌کننده قرار گرفت و پس از آن فارس و اصفهان بیشترین سهم را داشتند.',
    'در سطح محصول، فرش با ' + fa(f'{top_prod[0][1]:,}') + ' میلیون ریال بیشترین سهم فروش را به خود اختصاص داد و زعفران کمترین سهم را داشت.',
    'رشد دو رقمی فروش، نشانه‌ی روند مثبت فعالیت‌های تجاری در سال جاری است و تداوم آن نیازمند برنامه‌ریزی دقیق‌تر در زنجیره تأمین و توزیع است.',
])

# 2
s2 = add_slide('شاخص‌های کلیدی')
add_bullets(s2, [
    'مجموع فروش سال ۱۴۰۳: ' + fa(f'{total_1403:,}').replace('٬','٬') + ' میلیون ریال',
    'درصد رشد نسبت به سال ۱۴۰۲: ' + fa(f'{growth:.1f}') + '٪',
    'مجموع فروش سال ۱۴۰۲: ' + fa(f'{total_1402:,}') + ' میلیون ریال',
    'بیشترین سهم استانی: ' + top_prov[0][0] + ' با ' + fa(f'{top_prov[0][1]:,}') + ' میلیون ریال',
    'بیشترین سهم محصولی: ' + top_prod[0][0] + ' با ' + fa(f'{top_prod[0][1]:,}') + ' میلیون ریال',
])

# 3
s3 = add_slide('نمودار فروش')
cd = CategoryChartData()
cd.categories = [p for p, _ in top_prov]
cd.add_series('فروش ۱۴۰۳ (میلیون ریال)', [v for _, v in top_prov])
gf = s3.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1.2), Inches(1.4), Inches(10.9), Inches(5.4), cd)
chart = gf.chart
chart.has_title = True
chart.chart_title.text_frame.text = 'فروش سال ۱۴۰۳ به تفکیک استان'
for p in chart.chart_title.text_frame.paragraphs:
    rtl(p, PP_ALIGN.CENTER)
    for r in p.runs:
        style(r, 20, True)
chart.has_legend = False
plot = chart.plots[0]
plot.has_data_labels = True
plot.data_labels.number_format = '#,##0'
plot.data_labels.number_format_is_linked = False
plot.data_labels.font.size = Pt(12)
plot.data_labels.font.name = FONT
ser = plot.series[0]
ser.format.fill.solid()
ser.format.fill.fore_color.rgb = RGBColor(0x2E, 0x75, 0xB6)
for ax in (chart.category_axis, chart.value_axis):
    ax.tick_labels.font.size = Pt(14)
    ax.tick_labels.font.name = FONT

# 4
s4 = add_slide('پیشنهادها')
add_bullets(s4, [
    'تمرکز بر توسعه سهم استان گیلان و فارس از طریق تقویت شبکه توزیع و حضور در بازارهای هدف.',
    'افزایش سرمایه‌گذاری در خط تولید فرش و گز به عنوان دو محصول با بیشترین فروش، همراه با بهبود کیفیت بسته‌بندی.',
    'تدوین برنامه تشویقی برای استان‌های کم‌بازده مانند تهران و خراسان رضوی با هدف متوازن‌سازی فروش استانی.',
    'بازبینی فصلی شاخص‌های فروش و رشد سالانه، و گزارش‌دهی منظم به هیئت‌مدیره در پایان هر دوره سه‌ماهه.',
])

prs.save('گزارش_مدیریتی.pptx')
print('ok', total_1403, round(growth, 1))
