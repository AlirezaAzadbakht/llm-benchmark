#!/usr/bin/env python3
"""Agent tasks: fixtures, checkers and reference solutions. Runs under the bundled Python (openpyxl, python-pptx).

  tasks.py list                -> JSON list of tasks
  tasks.py setup <id> <dir>    -> create the fixture files
  tasks.py check <id> <dir>    -> JSON {"pass": bool, "detail": str}
  tasks.py solve <id> <dir>    -> reference solution (self-test and mock server)
  tasks.py selftest            -> each checker fails the untouched fixture and passes the reference solution
"""
import csv, datetime, json, os, random, re, subprocess, sys, tempfile

import openpyxl
from openpyxl.chart import BarChart, Reference
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Inches

REGIONS = ["North", "South", "East", "West"]
FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def norm(s):
    s = str(s or "").translate(FA_DIGITS).replace("ي", "ی").replace("ك", "ک").replace("‌", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def nums(s):
    return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", norm(s).replace("٬", ",").replace("٫", "."))]


def p(d, *a):
    return os.path.join(d, *a)


# ---------- shared fixtures ----------
def sales_rows():
    rng, rows = random.Random(42), []
    for _ in range(60):
        d = datetime.datetime(2025, 1, 1) + datetime.timedelta(days=rng.randint(0, 364))
        rows.append([d, rng.choice(REGIONS), rng.choice(["Widget", "Gadget", "Gizmo", "Sprocket"]), rng.randint(1, 50), round(rng.uniform(5, 120), 2)])
    return sorted(rows, key=lambda r: r[0])


def make_sales(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sales"
    ws.append(["Date", "Region", "Product", "Units", "UnitPrice"])
    for r in sales_rows():
        ws.append(r)
    wb.save(path)


def region_totals():
    units, rev = {r: 0 for r in REGIONS}, {r: 0.0 for r in REGIONS}
    for d, reg, _, u, pr in sales_rows():
        units[reg] += u
        rev[reg] += u * pr
    return units, {k: round(v, 2) for k, v in rev.items()}


DECK = [("Acme Annual Review", ["Results for fiscal 2025", "Prepared by the Acme strategy office"]),
        ("Agenda", ["Highlights of the year", "Growth plans", "Roadmap", "Questions"]),
        ("Growth Strategey for Acme", ["Expand to three new markets", "Double partner channel revenue", "Acme brand refresh"]),
        ("Acme Product Roadmap", ["Q1: launch Acme Cloud", "Q2: mobile app", "Q3: enterprise tier"]),
        ("Appendix", ["Detailed financial tables", "Methodology notes"]),
        ("Q&A", ["Thank you", "Questions welcome"])]


def make_deck(path):
    prs = Presentation()
    for title, bullets in DECK:
        s = prs.slides.add_slide(prs.slide_layouts[1])
        s.shapes.title.text = title
        tf = s.placeholders[1].text_frame
        tf.text = bullets[0]
        for b in bullets[1:]:
            tf.add_paragraph().text = b
    prs.save(path)


def slide_title(s):
    if s.shapes.title is not None and s.shapes.title.has_text_frame:
        return s.shapes.title.text_frame.text.strip()
    for sh in s.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip():
            return sh.text_frame.text.strip()
    return ""


def slide_texts(s, skip_title=False):
    out = []
    for sh in s.shapes:
        if skip_title and s.shapes.title is not None and sh.shape_id == s.shapes.title.shape_id:
            continue
        if sh.has_text_frame:
            out += [para.text.strip() for para in sh.text_frame.paragraphs if para.text.strip()]
    return out


def all_text(prs):
    return "\n".join(t for s in prs.slides for t in slide_texts(s))


# ---------- Excel ----------
def xlsx_answer_setup(d):
    make_sales(p(d, "sales.xlsx"))


def xlsx_answer_expected():
    return round(sum(u * pr for dt, reg, _, u, pr in sales_rows() if reg == "North" and 4 <= dt.month <= 6), 2)


def xlsx_answer_check(d):
    got = nums(open(p(d, "answer.txt"), encoding="utf-8").read())
    want = xlsx_answer_expected()
    return bool(got) and abs(got[0] - want) <= 0.011, "want %s got %s" % (want, got[:1])


def xlsx_answer_solve(d):
    open(p(d, "answer.txt"), "w").write("%.2f\n" % xlsx_answer_expected())


def xlsx_formula_check(d):
    ws = openpyxl.load_workbook(p(d, "sales_with_revenue.xlsx"))["Sales"]
    if norm(ws["F1"].value) != "revenue":
        return False, "F1 is %r" % ws["F1"].value
    for r in range(2, 62):
        v = str(ws.cell(r, 6).value or "").upper().replace("$", "")
        if not (v.startswith("=") and "D%d" % r in v and "E%d" % r in v):
            return False, "F%d is %r, want a Units*UnitPrice formula" % (r, ws.cell(r, 6).value)
    for r in range(62, ws.max_row + 1):
        if norm(ws.cell(r, 1).value) == "total":
            f = str(ws.cell(r, 6).value or "").upper().replace("$", "")
            ok = "SUM(" in f and "F2" in f and "F61" in f
            return ok, "" if ok else "total formula %r" % f
    return False, "no Total row"


def xlsx_formula_solve(d):
    wb = openpyxl.load_workbook(p(d, "sales.xlsx"))
    ws = wb["Sales"]
    ws["F1"] = "Revenue"
    for r in range(2, 62):
        ws.cell(r, 6, "=D%d*E%d" % (r, r))
    ws["A62"], ws["F62"] = "Total", "=SUM(F2:F61)"
    wb.save(p(d, "sales_with_revenue.xlsx"))


CLEAN_FMTS = ["%Y-%m-%d", "%d %b %Y", "%B %d, %Y", "%Y/%m/%d"]


def clean_rows():
    rng, rows, seen = random.Random(7), [], set()
    names = ["Ava Hale", "Ben Quinn", "Cara Vance", "Dev Marsh", "Eli Pryor", "Fay Draper", "Gus Lowell", "Hana Sutton"]
    while len(rows) < 20:
        r = (rng.choice(names), datetime.date(2025, rng.randint(1, 12), rng.randint(13, 28)), round(rng.uniform(10, 500), 2))
        if r not in seen:
            seen.add(r)
            rows.append(r)
    return rows


def xlsx_clean_setup(d):
    rng = random.Random(8)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Customer export"])
    ws.append(["generated 2025-07-01 by CRM"])
    ws.append(["Name", "Date", "Amount"])
    raw = [[rng.choice(["  ", " ", ""]) + n + rng.choice(["  ", " ", ""]), dt.strftime(rng.choice(CLEAN_FMTS)), a] for n, dt, a in clean_rows()]
    raw += [list(r) for r in rng.sample(raw, 5)]
    rng.shuffle(raw)
    for r in raw:
        ws.append(r)
    wb.save(p(d, "messy.xlsx"))


def xlsx_clean_check(d):
    ws = openpyxl.load_workbook(p(d, "clean.xlsx")).active
    head = [norm(c.value) for c in ws[1][:3]]
    if head != ["name", "date", "amount"]:
        return False, "header %s" % head
    got = set()
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not any(v is not None for v in row[:3]):
            continue
        n, dt, a = row[:3]
        if not isinstance(dt, (datetime.date, datetime.datetime)):
            return False, "Date %r is not a date cell" % (dt,)
        if n != str(n).strip():
            return False, "untrimmed name %r" % n
        got.add((n, dt.date() if isinstance(dt, datetime.datetime) else dt, round(float(a), 2)))
    want = set(clean_rows())
    return got == want and ws.max_row - 1 >= 20, "rows %d (want 20 unique), match=%s" % (ws.max_row - 1, got == want)


def xlsx_clean_solve(d):
    ws = openpyxl.load_workbook(p(d, "messy.xlsx")).active
    seen, out = set(), []
    for n, dt, a in ws.iter_rows(min_row=4, values_only=True):
        for f in CLEAN_FMTS:
            try:
                dt2 = datetime.datetime.strptime(dt, f)
                break
            except ValueError:
                pass
        r = (n.strip(), dt2, a)
        if r not in seen:
            seen.add(r)
            out.append(r)
    wb = openpyxl.Workbook()
    w = wb.active
    w.append(["Name", "Date", "Amount"])
    for r in out:
        w.append(list(r))
    wb.save(p(d, "clean.xlsx"))


def xlsx_summary_check(d):
    wb = openpyxl.load_workbook(p(d, "sales_summary.xlsx"))
    if "Summary" not in wb.sheetnames or "Sales" not in wb.sheetnames:
        return False, "sheets %s" % wb.sheetnames
    got = {str(a).strip(): b for a, b, *_ in wb["Summary"].iter_rows(min_row=2, values_only=True) if a}
    want = region_totals()[0]
    ok = all(isinstance(got.get(r), (int, float)) and abs(got[r] - want[r]) < 1e-6 for r in REGIONS)
    return ok, "want %s got %s" % (want, got)


def xlsx_summary_solve(d):
    wb = openpyxl.load_workbook(p(d, "sales.xlsx"))
    ws = wb.create_sheet("Summary")
    ws.append(["Region", "Units"])
    for r, u in region_totals()[0].items():
        ws.append([r, u])
    wb.save(p(d, "sales_summary.xlsx"))


def orders():
    rng = random.Random(5)
    cust = [("C%02d" % i, "Customer %d" % i, rng.choice(["Iran", "Turkey", "Germany", "Brazil", "Japan", "Kenya"])) for i in range(1, 11)]
    return cust, [("O%03d" % i, rng.choice(cust)[0], rng.randint(10, 900)) for i in range(1, 31)]


def xlsx_lookup_setup(d):
    cust, ords = orders()
    wb = openpyxl.Workbook()
    o = wb.active
    o.title = "Orders"
    o.append(["OrderID", "CustomerID", "Amount"])
    for r in ords:
        o.append(list(r))
    c = wb.create_sheet("Customers")
    c.append(["CustomerID", "Name", "Country"])
    for r in cust:
        c.append(list(r))
    wb.save(p(d, "orders.xlsx"))


def xlsx_lookup_check(d):
    ws = openpyxl.load_workbook(p(d, "orders_enriched.xlsx"))["Orders"]
    cust, ords = orders()
    country = {c[0]: c[2] for c in cust}
    if norm(ws["D1"].value) != "country":
        return False, "D1 is %r" % ws["D1"].value
    for i, (oid, cid, _) in enumerate(ords, start=2):
        v = ws.cell(i, 4).value
        is_formula = isinstance(v, str) and v.startswith("=") and re.search(r"LOOKUP|INDEX", v.upper())
        if v != country[cid] and not is_formula:
            return False, "D%d=%r want %r" % (i, v, country[cid])
    return True, ""


def xlsx_lookup_solve(d):
    wb = openpyxl.load_workbook(p(d, "orders.xlsx"))
    country = {r[0]: r[2] for r in wb["Customers"].iter_rows(min_row=2, values_only=True)}
    ws = wb["Orders"]
    ws["D1"] = "Country"
    for r in range(2, ws.max_row + 1):
        ws.cell(r, 4, country[ws.cell(r, 2).value])
    wb.save(p(d, "orders_enriched.xlsx"))


def xlsx_chart_check(d):
    wb = openpyxl.load_workbook(p(d, "region_chart.xlsx"))
    if "ByRegion" not in wb.sheetnames:
        return False, "sheets %s" % wb.sheetnames
    ws = wb["ByRegion"]
    got = {str(a).strip(): b for a, b, *_ in ws.iter_rows(min_row=2, values_only=True) if a}
    want = region_totals()[0]
    if not all(isinstance(got.get(r), (int, float)) and abs(got[r] - want[r]) < 1e-6 for r in REGIONS):
        return False, "values %s want %s" % (got, want)
    bars = [c for c in ws._charts if c.tagname == "barChart"]
    return bool(bars), "" if bars else "no bar chart on ByRegion (charts: %s)" % [c.tagname for c in ws._charts]


def xlsx_chart_solve(d):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ByRegion"
    ws.append(["Region", "Units"])
    for r, u in region_totals()[0].items():
        ws.append([r, u])
    ch = BarChart()
    ch.add_data(Reference(ws, min_col=2, min_row=1, max_row=5), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=2, max_row=5))
    ws.add_chart(ch, "D2")
    wb.save(p(d, "region_chart.xlsx"))


def xlsx_format_check(d):
    ws = openpyxl.load_workbook(p(d, "sales_formatted.xlsx"))["Sales"]
    e = ws["E2"].number_format
    if "$" not in e or "0.00" not in e:
        return False, "E2 format %r" % e
    if not all(ws.cell(1, c).font.bold for c in range(1, 6)):
        return False, "header not bold"
    if ws.freeze_panes != "A2":
        return False, "freeze_panes %r" % ws.freeze_panes
    f = ws["A2"].number_format.lower().replace("\\", "").replace('"', "")
    return f.startswith("yyyy-mm-dd"), "date format %r" % ws["A2"].number_format


def xlsx_format_solve(d):
    from openpyxl.styles import Font
    wb = openpyxl.load_workbook(p(d, "sales.xlsx"))
    ws = wb["Sales"]
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in range(2, ws.max_row + 1):
        ws.cell(r, 5).number_format = '"$"#,##0.00'
        ws.cell(r, 1).number_format = "yyyy-mm-dd"
    ws.freeze_panes = "A2"
    wb.save(p(d, "sales_formatted.xlsx"))


FA_HEAD = ["نام", "شهر", "حقوق"]


def fa_people():
    rng = random.Random(9)
    names = ["سارا کریمی", "علی رضایی", "مریم احمدی", "رضا موسوی", "نگار حسینی", "حسین جعفری", "الهام صادقی", "امید نوری",
             "پریسا کاظمی", "کاوه رحیمی", "مهسا شریفی", "بهرام محمدی"]
    return [(n, rng.choice(["تهران", "شیراز", "اصفهان", "تبریز", "مشهد"]), rng.randint(20, 90) * 1000000) for n in names]


def to_fa(n):
    return str(n).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def xlsx_fa_csv_setup(d):
    with open(p(d, "employees_fa.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(FA_HEAD)
        for n, c, s in fa_people():
            w.writerow([n, c, to_fa(s)])


def xlsx_fa_csv_check(d):
    ws = openpyxl.load_workbook(p(d, "employees.xlsx")).active
    if not ws.sheet_view.rightToLeft:
        return False, "sheet is not right-to-left"
    if [norm(c.value) for c in ws[1][:3]] != [norm(h) for h in FA_HEAD]:
        return False, "header %s" % [c.value for c in ws[1][:3]]
    if not all(c.font.bold for c in ws[1][:3]):
        return False, "header not bold"
    for i, (n, c, s) in enumerate(fa_people(), start=2):
        v = ws.cell(i, 3)
        if not isinstance(v.value, (int, float)) or v.value != s:
            return False, "C%d=%r want number %d" % (i, v.value, s)
        if "#,##0" not in v.number_format:
            return False, "C%d format %r lacks thousands separator" % (i, v.number_format)
    return True, ""


def xlsx_fa_csv_solve(d):
    from openpyxl.styles import Font
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.sheet_view.rightToLeft = True
    rows = list(csv.reader(open(p(d, "employees_fa.csv"), encoding="utf-8")))
    ws.append(rows[0])
    for n, c, s in rows[1:]:
        ws.append([n, c, int(s.translate(FA_DIGITS))])
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in range(2, ws.max_row + 1):
        ws.cell(r, 3).number_format = "#,##0"
    wb.save(p(d, "employees.xlsx"))


def fa_sales():
    rng = random.Random(11)
    return [(rng.choice(["اصفهان", "فارس", "گیلان", "خراسان رضوی", "تهران"]), rng.choice(["فرش", "زعفران", "پسته", "گز"]), rng.randint(1, 80))
            for _ in range(40)]


def xlsx_fa_answer_setup(d):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "فروش"
    ws.append(["استان", "محصول", "تعداد"])
    for r in fa_sales():
        ws.append(list(r))
    wb.save(p(d, "فروش.xlsx"))


def xlsx_fa_answer_check(d):
    want = sum(n for s, _, n in fa_sales() if s == "اصفهان")
    got = nums(open(p(d, "answer.txt"), encoding="utf-8").read())
    return bool(got) and got[0] == want, "want %d got %s" % (want, got[:1])


def xlsx_fa_answer_solve(d):
    open(p(d, "answer.txt"), "w").write(str(sum(n for s, _, n in fa_sales() if s == "اصفهان")))


def recon():
    """(bank rows, ledger rows, expected {(source, txnid, reason)}). Bank dates lag the ledger by 1-2 days on some
    matched rows, and some ledger TxnIDs are lowercased/padded: neither is a discrepancy."""
    rng = random.Random(21)
    descs = ["Office supplies", "Client payment", "Payroll", "Rent", "Software license", "Travel", "Utilities", "Consulting fee"]
    base = [["TX-%04d" % (1001 + i), datetime.datetime(2025, 3, 1) + datetime.timedelta(days=rng.randint(0, 29)),
             round(rng.uniform(50, 5000), 2), rng.choice(descs)] for i in range(42)]
    k = rng.sample(range(42), 11)
    bank_only, ledger_only, amount, shifted = k[:3], k[3:6], k[6:8], k[8:]
    bank, ledger = [], []
    for i, (t, dt, a, de) in enumerate(base):
        if i not in ledger_only:
            bank.append([t, dt + datetime.timedelta(days=rng.choice([1, 2])) if i in shifted else dt, a, de])
        if i not in bank_only:
            ledger.append([" %s " % t.lower() if i % 5 == 0 else t, dt,
                           round(a + rng.choice([-1, 1]) * rng.uniform(5, 90), 2) if i in amount else a, de])
    want = ({("bank", base[i][0].lower(), "missing") for i in bank_only} | {("ledger", base[i][0].lower(), "missing") for i in ledger_only}
            | {("both", base[i][0].lower(), "amount mismatch") for i in amount})
    return sorted(bank, key=lambda r: r[1]), sorted(ledger, key=lambda r: r[1]), want


def xlsx_reconcile_setup(d):
    for name, rows in zip(("bank.xlsx", "ledger.xlsx"), recon()):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["TxnID", "Date", "Amount", "Description"])
        for r in rows:
            ws.append(r)
        wb.save(p(d, name))


def xlsx_reconcile_check(d):
    rows = [r for r in openpyxl.load_workbook(p(d, "unmatched.xlsx")).active.iter_rows(values_only=True) if any(v is not None for v in r)]
    head = [norm(h).replace(" ", "") for h in rows[0]]
    if not {"source", "txnid", "reason"} <= set(head):
        return False, "header %s" % list(rows[0])
    s, t, r = (head.index(k) for k in ("source", "txnid", "reason"))
    why = lambda v: "amount mismatch" if "amount" in norm(v) else "missing" if "missing" in norm(v) else norm(v)
    got = {(norm(x[s]), norm(x[t]), why(x[r])) for x in rows[1:]}
    want = recon()[2]
    return got == want, "missing %s extra %s" % (sorted(want - got)[:4], sorted(got - want)[:4])


def xlsx_reconcile_solve(d):
    load = lambda f: {norm(r[0]): r[2] for r in openpyxl.load_workbook(p(d, f)).active.iter_rows(min_row=2, values_only=True)}
    b, l = load("bank.xlsx"), load("ledger.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Source", "TxnID", "Reason"])
    for k in sorted(b.keys() - l.keys()):
        ws.append(["bank", k.upper(), "missing"])
    for k in sorted(l.keys() - b.keys()):
        ws.append(["ledger", k.upper(), "missing"])
    for k in sorted(b.keys() & l.keys()):
        if abs(b[k] - l[k]) > 0.005:
            ws.append(["both", k.upper(), "amount mismatch"])
    wb.save(p(d, "unmatched.xlsx"))


def pivot_rows():
    """Unsorted, Jul 2024 - Jun 2025, ~15% of region names in odd case or padded."""
    rng, rows = random.Random(31), []
    for _ in range(300):
        reg = rng.choice(REGIONS)
        rows.append([datetime.datetime(2024, 7, 1, rng.randint(8, 18)) + datetime.timedelta(days=rng.randint(0, 364)),
                     reg if rng.random() < 0.85 else rng.choice([reg.lower(), reg.upper(), reg + " "]), round(rng.uniform(100, 5000), 2)])
    return rows


def pivot_want():
    m, out, prev = {}, [], None
    for dt, reg, a in pivot_rows():
        m.setdefault(dt.strftime("%Y-%m"), dict.fromkeys(REGIONS, 0.0))[reg.strip().title()] += a
    for k in sorted(m):
        t = sum(m[k].values())
        out.append((k, [m[k][r] for r in REGIONS] + [t], None if prev is None else (t - prev) / prev * 100))
        prev = t
    return out


def xlsx_pivot_setup(d):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"
    ws.append(["Date", "Region", "Amount"])
    for r in pivot_rows():
        ws.append(r)
    wb.save(p(d, "transactions.xlsx"))


def xlsx_pivot_check(d):
    wb = openpyxl.load_workbook(p(d, "transactions_pivot.xlsx"))
    if "Pivot" not in wb.sheetnames or "Transactions" not in wb.sheetnames:
        return False, "sheets %s" % wb.sheetnames
    rows = [r for r in wb["Pivot"].iter_rows(values_only=True) if any(v is not None for v in r)]
    head, keys = [norm(h).replace(" ", "") for h in rows[0]], [r.lower() for r in REGIONS] + ["total"]
    if not set(keys + ["mom%"]) <= set(head):
        return False, "header %s" % list(rows[0])
    want = pivot_want()
    if len(rows) - 1 != len(want):
        return False, "%d month rows, want %d" % (len(rows) - 1, len(want))
    for row, (m, vals, mom) in zip(rows[1:], want):
        got = row[0].strftime("%Y-%m") if isinstance(row[0], datetime.datetime) else str(row[0]).strip()
        if got != m:
            return False, "month %r, want %s" % (row[0], m)
        for k, e in zip(keys, vals):
            v = row[head.index(k)]
            if not isinstance(v, (int, float)) or abs(v - e) > 0.01:
                return False, "%s %s=%r, want %.2f" % (m, k, v, e)
        v = row[head.index("mom%")]
        if (mom is None and v not in (None, "")) or (mom is not None and (not isinstance(v, (int, float)) or abs(v - mom) > 0.1)):
            return False, "%s MoM %%=%r, want %s" % (m, v, mom if mom is None else "%.2f" % mom)
    return True, ""


def xlsx_pivot_solve(d):
    wb = openpyxl.load_workbook(p(d, "transactions.xlsx"))
    ws = wb.create_sheet("Pivot")
    ws.append(["Month"] + REGIONS + ["Total", "MoM %"])
    for m, vals, mom in pivot_want():
        ws.append([m] + [round(v, 2) for v in vals] + [None if mom is None else round(mom, 1)])
    wb.save(p(d, "transactions_pivot.xlsx"))


# ---------- PowerPoint ----------
def deck_setup(d):
    make_deck(p(d, "deck.pptx"))


def pptx_outline_check(d):
    text = open(p(d, "outline.md"), encoding="utf-8").read()
    heads = [l[3:].strip() for l in text.splitlines() if l.startswith("## ")]
    if heads != [t for t, _ in DECK]:
        return False, "headings %s" % heads
    lines = {norm(l.lstrip("-*• ").strip()) for l in text.splitlines() if l.strip().startswith(("-", "*", "•"))}
    miss = [b for _, bs in DECK[1:] for b in bs if norm(b) not in lines]
    return not miss, "missing bullets %s" % miss[:3]


def pptx_outline_solve(d):
    prs = Presentation(p(d, "deck.pptx"))
    out = []
    for s in prs.slides:
        out.append("## " + slide_title(s))
        out += ["- " + t for t in slide_texts(s, skip_title=True)]
    open(p(d, "outline.md"), "w").write("\n".join(out) + "\n")


def pptx_edit_check(d):
    prs = Presentation(p(d, "deck_edited.pptx"))
    t = all_text(prs)
    n_acme = sum(x.count("Acme") for title, bs in DECK for x in [title] + bs)
    if len(prs.slides) != 6 or "Acme" in t or t.count("Zenith") != n_acme:
        return False, "slides=%d Acme left=%d Zenith=%d/%d" % (len(prs.slides), t.count("Acme"), t.count("Zenith"), n_acme)
    title = slide_title(prs.slides[2])
    return title == "Growth Strategy for Zenith", "slide 3 title %r" % title


def pptx_edit_solve(d):
    prs = Presentation(p(d, "deck.pptx"))
    for i, s in enumerate(prs.slides):
        for sh in s.shapes:
            if sh.has_text_frame:
                for para in sh.text_frame.paragraphs:
                    for r in para.runs:
                        r.text = r.text.replace("Acme", "Zenith").replace("Strategey", "Strategy")
    prs.save(p(d, "deck_edited.pptx"))


def pptx_build_setup(d):
    make_sales(p(d, "sales.xlsx"))


def pptx_build_check(d):
    prs = Presentation(p(d, "report.pptx"))
    sl = list(prs.slides)
    if len(sl) != 6:
        return False, "%d slides, want 6" % len(sl)
    if "sales report 2025" not in norm(slide_title(sl[0])):
        return False, "title slide %r" % slide_title(sl[0])
    units, rev = region_totals()
    for s, r in zip(sl[1:5], REGIONS):
        if norm(slide_title(s)) != r.lower():
            return False, "slide title %r want %s" % (slide_title(s), r)
        ns = nums(" ".join(slide_texts(s, skip_title=True)))
        if float(units[r]) not in ns or not any(abs(x - rev[r]) < 0.011 for x in ns):
            return False, "%s slide lacks units %d / revenue %.2f: %s" % (r, units[r], rev[r], ns)
    last = sl[5]
    if norm(slide_title(last)) != "units by region":
        return False, "last title %r" % slide_title(last)
    has = any(getattr(sh, "has_chart", False) and sh.has_chart or sh.shape_type == MSO_SHAPE_TYPE.PICTURE for sh in last.shapes)
    return has, "" if has else "no chart on last slide"


def pptx_build_solve(d):
    units, rev = region_totals()
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[0])
    s.shapes.title.text = "Sales Report 2025"
    for r in REGIONS:
        s = prs.slides.add_slide(prs.slide_layouts[1])
        s.shapes.title.text = r
        s.placeholders[1].text_frame.text = "Total units: %d" % units[r]
        s.placeholders[1].text_frame.add_paragraph().text = "Total revenue: %.2f" % rev[r]
    s = prs.slides.add_slide(prs.slide_layouts[5])
    s.shapes.title.text = "Units by Region"
    cd = CategoryChartData()
    cd.categories = REGIONS
    cd.add_series("Units", [units[r] for r in REGIONS])
    s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1.5), Inches(8), Inches(5), cd)
    prs.save(p(d, "report.pptx"))


def pptx_notes_check(d):
    prs = Presentation(p(d, "deck_notes.pptx"))
    if len(prs.slides) != 6:
        return False, "%d slides" % len(prs.slides)
    for i, s in enumerate(prs.slides, 1):
        n = s.notes_slide.notes_text_frame.text.strip() if s.has_notes_slide else ""
        if not n.startswith("Note:") or len(n) < 15:
            return False, "slide %d notes %r" % (i, n[:60])
    return True, ""


def pptx_notes_solve(d):
    prs = Presentation(p(d, "deck.pptx"))
    for s in prs.slides:
        s.notes_slide.notes_text_frame.text = "Note: this slide covers %s." % slide_title(s)
    prs.save(p(d, "deck_notes.pptx"))


FA_TITLES = ["گزارش پروژه آریا", "اهداف", "زمان‌بندی"]


def pptx_fa_build_check(d):
    prs = Presentation(p(d, "ارائه.pptx"))
    sl = list(prs.slides)
    if len(sl) != 3:
        return False, "%d slides, want 3" % len(sl)
    for s, t in zip(sl, FA_TITLES):
        if norm(t) not in norm(slide_title(s)):
            return False, "title %r want %r" % (slide_title(s), t)
    for s in sl[1:]:
        if len(slide_texts(s, skip_title=True)) < 3:
            return False, "slide %r has %d items, want 3" % (slide_title(s), len(slide_texts(s, skip_title=True)))
    letters = [c for c in all_text(prs) if c.isalpha()]
    fa = sum(1 for c in letters if "؀" <= c <= "ۿ" or "ﭐ" <= c <= "﻿")
    return fa >= 0.8 * len(letters), "Persian letters %d/%d" % (fa, len(letters))


def pptx_fa_build_solve(d):
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[0])
    s.shapes.title.text = FA_TITLES[0]
    for t, items in ((FA_TITLES[1], ["افزایش فروش", "کاهش هزینه", "رضایت مشتری"]), (FA_TITLES[2], ["فاز اول: طراحی", "فاز دوم: ساخت", "فاز سوم: عرضه"])):
        s = prs.slides.add_slide(prs.slide_layouts[1])
        s.shapes.title.text = t
        tf = s.placeholders[1].text_frame
        tf.text = items[0]
        for it in items[1:]:
            tf.add_paragraph().text = it
    prs.save(p(d, "ارائه.pptx"))


def pptx_reorder_check(d):
    prs = Presentation(p(d, "deck_reordered.pptx"))
    got = [slide_title(s) for s in prs.slides]
    want = [DECK[0][0], DECK[5][0], DECK[1][0], DECK[2][0], DECK[3][0]]
    return got == want, "order %s" % got


def pptx_reorder_solve(d):
    prs = Presentation(p(d, "deck.pptx"))
    lst = prs.slides._sldIdLst
    ids = list(lst)
    prs.part.drop_rel(ids[4].rId)
    lst.remove(ids[4])
    lst.remove(ids[5])
    lst.insert(1, ids[5])
    prs.save(p(d, "deck_reordered.pptx"))


FA_EXEC = ["خلاصه مدیریتی", "شاخص‌های کلیدی", "نمودار فروش", "پیشنهادها"]


def fa_yearly():
    rng, rows = random.Random(13), []
    for _ in range(30):  # 1403 rows scale a 1402 row by 0.95-1.4: growth clearly positive
        a, pr = rng.randint(50, 900), rng.choice(["فرش", "زعفران", "پسته", "گز"])
        for y, v in ((1402, a), (1403, int(a * rng.uniform(0.95, 1.4)))):
            rows.append((y, rng.choice(["اصفهان", "فارس", "گیلان", "خراسان رضوی", "تهران"]), pr, v))
    rng.shuffle(rows)
    return rows


def fa_exec_kpis():
    t2, t3 = (sum(a for y, _, _, a in fa_yearly() if y == yr) for yr in (1402, 1403))
    return t3, (t3 - t2) / t2 * 100


def paras(shapes):
    for sh in shapes:
        if hasattr(sh, "shapes"):
            yield from paras(sh.shapes)
        elif sh.has_text_frame:
            yield from sh.text_frame.paragraphs
        elif getattr(sh, "has_table", False):
            for c in sh.table.iter_cells():
                yield from c.text_frame.paragraphs


def pptx_fa_exec_setup(d):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "فروش"
    ws.append(["سال", "استان", "محصول", "مبلغ (میلیون ریال)"])
    for y, s, pr, a in fa_yearly():
        ws.append([to_fa(y), s, pr, a])
    wb.save(p(d, "فروش_سالانه.xlsx"))


def pptx_fa_exec_check(d):
    sl = list(Presentation(p(d, "گزارش_مدیریتی.pptx")).slides)
    if len(sl) != 4:
        return False, "%d slides, want 4" % len(sl)
    for s, t in zip(sl, FA_EXEC):
        if norm(t).replace(" ", "") not in norm(slide_title(s)).replace(" ", ""):
            return False, "title %r want %r" % (slide_title(s), t)
    text = [[x.text.strip() for x in paras(s.shapes) if x.text.strip()] for s in sl]
    if min(len(text[0]), len(text[3])) < 3:  # title + 2 points
        return False, "summary/recommendation slides need 2+ points: %s" % [text[0], text[3]]
    total, growth = fa_exec_kpis()
    ns = nums(" ".join(text[1]))
    if not any(abs(n - total) < 0.5 for n in ns) or not any(abs(n - growth) < 0.051 for n in ns):
        return False, "KPI slide numbers %s, want total %d and growth %.1f" % (ns, total, growth)
    if not any(getattr(sh, "has_chart", False) for sh in sl[2].shapes):
        return False, "no native chart on slide 3"
    lat = re.findall(r"[A-Za-z]+", " ".join(t for ts in text for t in ts))
    if lat:
        return False, "Latin words %s" % lat[:5]
    bad = [x.text[:30] for s in sl for x in paras(s.shapes) if x.text.strip() and (x._p.pPr is None or x._p.pPr.get("rtl") not in ("1", "true"))]
    return not bad, "%d paragraphs without rtl=1: %s" % (len(bad), bad[:3])


def pptx_fa_exec_solve(d):
    total, growth = fa_exec_kpis()
    by = {}
    for y, s, _, a in fa_yearly():
        by[s] = by.get(s, 0) + a * (y == 1403)
    body = [["فروش سال ۱۴۰۳ نسبت به سال قبل رشد کرد", "بیشترین فروش در استان " + max(by, key=by.get) + " بود"],
            ["مجموع فروش ۱۴۰۳: %s میلیون ریال" % to_fa("{:,}".format(total)).replace(",", "٬"),
             "رشد نسبت به ۱۴۰۲: %s٪" % to_fa("%.1f" % growth).replace(".", "٫")],
            None, ["تمرکز بر استان‌های پرفروش", "افزایش صادرات زعفران"]]
    prs = Presentation()
    for t, b in zip(FA_EXEC, body):
        s = prs.slides.add_slide(prs.slide_layouts[5 if b is None else 1])
        s.shapes.title.text = t
        if b is None:
            cd = CategoryChartData()
            cd.categories = list(by)
            cd.add_series("فروش ۱۴۰۳", list(by.values()))
            s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(1.5), Inches(8), Inches(5), cd)
        else:
            tf = s.placeholders[1].text_frame
            tf.text = b[0]
            for x in b[1:]:
                tf.add_paragraph().text = x
        for x in paras(s.shapes):
            x._p.get_or_add_pPr().set("rtl", "1")
    prs.save(p(d, "گزارش_مدیریتی.pptx"))


# ---------- code ----------
CALC = '''def average(xs):
    return sum(xs) / (len(xs) - 1)


def median(xs):
    s = sorted(xs)
    return s[len(s) // 2]


def word_count(text):
    return len(text.split(" "))
'''
TEST = '''import unittest
from calc import average, median, word_count


class T(unittest.TestCase):
    def test_average(self):
        self.assertEqual(average([2, 4, 6]), 4)

    def test_median_odd(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_median_even(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_word_count(self):
        self.assertEqual(word_count("  hello   big world "), 3)


if __name__ == "__main__":
    unittest.main()
'''


def code_fix_setup(d):
    open(p(d, "calc.py"), "w").write(CALC)
    open(p(d, "test_calc.py"), "w").write(TEST)


def tests_pass(d, mod, src):
    if open(p(d, mod + ".py"), "rb").read() != src.encode():
        return False, mod + ".py was modified"
    r = subprocess.run([sys.executable, "-m", "unittest", "-q", mod], cwd=d, capture_output=True, text=True, timeout=60)
    return r.returncode == 0, r.stderr[-300:]


def code_fix_check(d):
    return tests_pass(d, "test_calc", TEST)


def code_fix_solve(d):
    open(p(d, "calc.py"), "w").write('''def average(xs):
    return sum(xs) / len(xs)


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def word_count(text):
    return len(text.split())
''')


MULTI = {"Alpha": [["id", "name", "score"], [1, "ann", 9.5], [2, "bob", 7]],
         "Beta": [["k", "v", "w", "x"], ["a", 1, 2, 3]],
         "Gamma": [["شهر", "جمعیت"], ["شیراز", 1500000], ["یزد", 530000]]}


def code_xlsx2csv_setup(d):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, rows in MULTI.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
    wb.save(p(d, "multi.xlsx"))


def _cell(v):
    v = str(v).strip()
    try:
        return "%g" % float(v)
    except ValueError:
        return v


def code_xlsx2csv_check(d):
    if not os.path.exists(p(d, "xlsx2csv.py")):
        return False, "xlsx2csv.py missing"
    fresh = tempfile.mkdtemp()
    r = subprocess.run([sys.executable, "xlsx2csv.py", "multi.xlsx", fresh], cwd=d, capture_output=True, text=True, timeout=60)
    for out in (p(d, "out"), fresh):
        for name, rows in MULTI.items():
            f = p(out, name + ".csv")
            if not os.path.exists(f):
                return False, "missing %s (script stderr: %s)" % (f, r.stderr[-200:])
            got = [[_cell(c) for c in row] for row in csv.reader(open(f, encoding="utf-8-sig")) if row]
            if got != [[_cell(c) for c in row] for row in rows]:
                return False, "%s content %s" % (f, got[:3])
    return True, ""


def code_xlsx2csv_solve(d):
    open(p(d, "xlsx2csv.py"), "w").write('''import csv, os, sys
import openpyxl
wb = openpyxl.load_workbook(sys.argv[1], read_only=True)
os.makedirs(sys.argv[2], exist_ok=True)
for ws in wb.worksheets:
    with open(os.path.join(sys.argv[2], ws.title + ".csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(ws.iter_rows(values_only=True))
''')
    subprocess.run([sys.executable, "xlsx2csv.py", "multi.xlsx", "out"], cwd=d, check=True)


# Planted bugs: mutable default (Inventory), off-by-one (low_stock), coupon applied after tax + banker's rounding (total).
INV = {"__init__.py": "", "stock.py": '''class Inventory:
    def __init__(self, items={}):
        self.items = items

    def add(self, sku, qty):
        self.items[sku] = self.items.get(sku, 0) + qty

    def remove(self, sku, qty):
        if qty > self.items.get(sku, 0):
            raise ValueError("not enough " + sku)
        self.items[sku] -= qty

    def low_stock(self, threshold):
        """SKUs whose quantity is at or below threshold, sorted."""
        return sorted(s for s, q in self.items.items() if q < threshold)
''', "pricing.py": '''def subtotal(lines, prices):
    """lines: [(sku, qty)]; prices: {sku: unit price}."""
    return sum(prices[sku] * qty for sku, qty in lines)


def total(lines, prices, coupon=0, tax_pct=0):
    """Subtract the coupon from the subtotal, then add tax; round half up to cents."""
    return round(subtotal(lines, prices) * (1 + tax_pct / 100) - coupon, 2)
'''}
INV_TEST = '''import unittest
from inventory.pricing import total
from inventory.stock import Inventory


class T(unittest.TestCase):
    def test_separate_inventories(self):
        Inventory().add("bolt", 5)
        self.assertEqual(Inventory().items, {})

    def test_remove(self):
        inv = Inventory({"nut": 3})
        inv.remove("nut", 3)
        self.assertEqual(inv.items["nut"], 0)
        with self.assertRaises(ValueError):
            inv.remove("nut", 1)

    def test_low_stock(self):
        self.assertEqual(Inventory({"a": 2, "b": 5, "c": 9}).low_stock(5), ["a", "b"])

    def test_coupon_before_tax(self):
        self.assertEqual(total([("a", 2), ("b", 1)], {"a": 30, "b": 40}, coupon=10, tax_pct=8), 97.2)

    def test_round_half_up(self):
        self.assertEqual(total([("a", 1)], {"a": 0.125}), 0.13)
        self.assertEqual(total([("a", 1)], {"a": 2.675}), 2.68)


if __name__ == "__main__":
    unittest.main()
'''


def code_multi_fix_setup(d):
    os.makedirs(p(d, "inventory"))
    for name, src in INV.items():
        open(p(d, "inventory", name), "w").write(src)
    open(p(d, "test_inventory.py"), "w").write(INV_TEST)


def code_multi_fix_solve(d):
    open(p(d, "inventory", "stock.py"), "w").write(INV["stock.py"].replace("items={}", "items=None").replace(
        "self.items = items", "self.items = items if items is not None else {}").replace("q < threshold", "q <= threshold"))
    open(p(d, "inventory", "pricing.py"), "w").write("from decimal import Decimal, ROUND_HALF_UP\n\n\n" + INV["pricing.py"].replace(
        "return round(subtotal(lines, prices) * (1 + tax_pct / 100) - coupon, 2)",
        "t = (subtotal(lines, prices) - coupon) * (1 + tax_pct / 100)\n"
        "    return float(Decimal(repr(t)).quantize(Decimal(\"0.01\"), ROUND_HALF_UP))"))


# ---------- registry ----------
SALES = lambda d: make_sales(p(d, "sales.xlsx"))
# id: (category, lang, in --quick, prompt, setup, check, solve)
TASKS = {
    "xlsx_answer": ("excel", "en", True, "Using sales.xlsx (sheet Sales), what was the total revenue (Units × UnitPrice) for the North region "
                    "in Q2 2025 (April 1 to June 30)? Write only the number, rounded to 2 decimals, into answer.txt.",
                    xlsx_answer_setup, xlsx_answer_check, xlsx_answer_solve),
    "xlsx_formula": ("excel", "en", True, "In sales.xlsx, add a column F titled 'Revenue' to the Sales sheet containing an Excel formula "
                     "Units*UnitPrice for every data row (formulas, not hardcoded values). Below the last data row add a row with 'Total' "
                     "in column A and a SUM formula over the Revenue column in column F. Save the result as sales_with_revenue.xlsx.",
                     SALES, xlsx_formula_check, xlsx_formula_solve),
    "xlsx_clean": ("excel", "en", False, "messy.xlsx has two title rows above the header, exact duplicate rows, names with stray spaces, and "
                   "dates stored as text in mixed formats. Clean it: header (Name, Date, Amount) in row 1, exact duplicates removed, names "
                   "trimmed, and Date converted to real Excel date cells. Save as clean.xlsx.",
                   xlsx_clean_setup, xlsx_clean_check, xlsx_clean_solve),
    "xlsx_summary": ("excel", "en", False, "Add a sheet named 'Summary' to sales.xlsx with a header row 'Region', 'Units' and then one row per "
                     "region: the region name in column A and that region's total Units in column B, written as numbers. Keep the Sales "
                     "sheet. Save as sales_summary.xlsx.", SALES, xlsx_summary_check, xlsx_summary_solve),
    "xlsx_lookup": ("excel", "en", False, "In orders.xlsx, add a 'Country' column (column D) to the Orders sheet giving each order's customer "
                    "country, looked up from the Customers sheet. Save as orders_enriched.xlsx.",
                    xlsx_lookup_setup, xlsx_lookup_check, xlsx_lookup_solve),
    "xlsx_chart": ("excel", "en", False, "Create region_chart.xlsx from sales.xlsx: it must have a sheet 'ByRegion' with columns Region and "
                   "Units (total units per region, as numbers, header in row 1) and a native Excel bar chart of units per region on that "
                   "same sheet.", SALES, xlsx_chart_check, xlsx_chart_solve),
    "xlsx_format": ("excel", "en", False, "In sales.xlsx (Sales sheet): format UnitPrice (column E) as US dollars with 2 decimals, make the "
                    "header row bold, freeze the header row, and give the Date column the number format yyyy-mm-dd. Save as "
                    "sales_formatted.xlsx.", SALES, xlsx_format_check, xlsx_format_solve),
    "xlsx_fa_csv": ("excel", "fa", True, "فایل employees_fa.csv را به فایل اکسل employees.xlsx تبدیل کن. برگه باید راست‌به‌چپ باشد، "
                    "سطر عنوان پررنگ شود و ستون «حقوق» عدد واقعی (نه متن) با قالب جداکننده هزارگان (#,##0) باشد.",
                    xlsx_fa_csv_setup, xlsx_fa_csv_check, xlsx_fa_csv_solve),
    "xlsx_fa_answer": ("excel", "fa", False, "در فایل فروش.xlsx مجموع ستون «تعداد» برای استان اصفهان چقدر است؟ فقط عدد را در فایل "
                       "answer.txt بنویس.", xlsx_fa_answer_setup, xlsx_fa_answer_check, xlsx_fa_answer_solve),
    "xlsx_reconcile": ("excel", "en", False, "bank.xlsx (bank statement) and ledger.xlsx (our books) should hold the same transactions, "
                       "matched by TxnID. Reconcile them: a transaction is matched when it appears in both files with the same Amount; "
                       "posting dates may differ by up to 2 days and that alone is not a discrepancy. Write unmatched.xlsx with header "
                       "Source, TxnID, Reason and one row per discrepancy: Source 'bank' and Reason 'missing' for a transaction only in "
                       "the bank file, Source 'ledger' and Reason 'missing' for one only in the ledger, Source 'both' and Reason "
                       "'amount mismatch' when the amounts differ.", xlsx_reconcile_setup, xlsx_reconcile_check, xlsx_reconcile_solve),
    "xlsx_monthly_pivot": ("excel", "en", False, "transactions.xlsx (sheet Transactions) lists sales with Date, Region and Amount. Add a "
                           "sheet named 'Pivot' with header row Month, North, South, East, West, Total, MoM % and one row per month in "
                           "chronological order: Month as text 'YYYY-MM', each region's total Amount for that month, the month's Total, "
                           "and MoM % = percent change of Total versus the previous month (e.g. 5.3 for +5.3%; blank for the first "
                           "month). Write all figures as numeric values, not formulas. Keep the Transactions sheet and save as "
                           "transactions_pivot.xlsx.", xlsx_pivot_setup, xlsx_pivot_check, xlsx_pivot_solve),
    "pptx_outline": ("powerpoint", "en", True, "Extract the title and bullet points of every slide in deck.pptx into outline.md: for each "
                     "slide, in order, write '## <title>' followed by its bullet points as '- <text>' lines.",
                     deck_setup, pptx_outline_check, pptx_outline_solve),
    "pptx_edit": ("powerpoint", "en", False, "In deck.pptx, replace every occurrence of 'Acme' with 'Zenith' on all slides (titles and body "
                  "text) and fix the typo 'Strategey' in the third slide's title. Save as deck_edited.pptx.",
                  deck_setup, pptx_edit_check, pptx_edit_solve),
    "pptx_build": ("powerpoint", "en", False, "Using sales.xlsx, create report.pptx: slide 1 is a title slide 'Sales Report 2025'; then one "
                   "slide per region (North, South, East, West, in that order) titled with the region name, listing that region's total "
                   "units and total revenue (Units × UnitPrice, rounded to 2 decimals) as bullet points; the last slide is titled "
                   "'Units by Region' and contains a bar chart of total units per region.",
                   pptx_build_setup, pptx_build_check, pptx_build_solve),
    "pptx_notes": ("powerpoint", "en", False, "Add speaker notes to every slide in deck.pptx. Each note must start with 'Note:' followed by "
                   "a one-sentence summary of the slide. Save as deck_notes.pptx.", deck_setup, pptx_notes_check, pptx_notes_solve),
    "pptx_fa_build": ("powerpoint", "fa", True, "یک ارائه سه‌اسلایدی با نام ارائه.pptx بساز. اسلاید اول عنوان «گزارش پروژه آریا» دارد. "
                      "اسلاید دوم عنوان «اهداف» دارد و سه هدف پروژه را به صورت فهرست می‌آورد. اسلاید سوم عنوان «زمان‌بندی» دارد و "
                      "سه مرحله زمانی پروژه را فهرست می‌کند. همه متن‌ها فارسی باشند.",
                      lambda d: None, pptx_fa_build_check, pptx_fa_build_solve),
    "pptx_reorder": ("powerpoint", "en", False, "In deck.pptx, move the last slide ('Q&A') so it becomes the second slide, and delete the "
                     "slide titled 'Appendix'. Keep all other slides in their order. Save as deck_reordered.pptx.",
                     deck_setup, pptx_reorder_check, pptx_reorder_solve),
    "pptx_fa_exec": ("powerpoint", "fa", False, "با استفاده از داده‌های فایل فروش_سالانه.xlsx یک ارائه مدیریتی چهاراسلایدی با نام "
                     "گزارش_مدیریتی.pptx بساز. عنوان اسلایدها به ترتیب «خلاصه مدیریتی»، «شاخص‌های کلیدی»، «نمودار فروش» و «پیشنهادها» "
                     "باشد. در اسلاید «شاخص‌های کلیدی» مجموع فروش سال ۱۴۰۳ (به میلیون ریال، بدون اعشار) و درصد رشد آن نسبت به سال ۱۴۰۲ "
                     "(با یک رقم اعشار) را بنویس. اسلاید «نمودار فروش» باید یک نمودار واقعی پاورپوینت (نه تصویر) از فروش ۱۴۰۳ به "
                     "تفکیک استان داشته باشد. اسلایدهای «خلاصه مدیریتی» و «پیشنهادها» هر کدام دست‌کم دو بند داشته باشند. همه متن‌ها "
                     "فارسی و بدون کلمه انگلیسی باشند و همه پاراگراف‌ها راست‌به‌چپ تنظیم شوند (rtl=\"1\").",
                     pptx_fa_exec_setup, pptx_fa_exec_check, pptx_fa_exec_solve),
    "code_fix": ("code", "en", True, "The tests in test_calc.py fail. Fix calc.py so that all tests pass. Do not modify test_calc.py.",
                 code_fix_setup, code_fix_check, code_fix_solve),
    "code_xlsx2csv": ("code", "en", False, "Write a Python script xlsx2csv.py that takes an .xlsx path and an output directory as "
                      "arguments and writes one UTF-8 CSV file per sheet, named '<sheet name>.csv'. Then run it on multi.xlsx with "
                      "output directory out/.", code_xlsx2csv_setup, code_xlsx2csv_check, code_xlsx2csv_solve),
    "code_multi_fix": ("code", "en", False, "The tests in test_inventory.py fail. Fix the bugs in the inventory package so that all tests "
                       "pass (run them with `python3 -m unittest test_inventory`). Do not modify test_inventory.py.",
                       code_multi_fix_setup, lambda d: tests_pass(d, "test_inventory", INV_TEST), code_multi_fix_solve),
}


def check(tid, d):
    try:
        ok, detail = TASKS[tid][5](d)
        return {"pass": bool(ok), "detail": "" if ok else str(detail)[:400]}
    except Exception as e:
        return {"pass": False, "detail": "%s: %s" % (type(e).__name__, str(e)[:300])}


def selftest():
    bad = []
    for tid, t in TASKS.items():
        d = tempfile.mkdtemp(prefix=tid + "-")
        t[4](d)
        before = check(tid, d)
        t[6](d)
        after = check(tid, d)
        status = "ok" if not before["pass"] and after["pass"] else "BROKEN"
        if status != "ok":
            bad.append(tid)
        print("%-18s %s  untouched=%s solved=%s %s" % (tid, status, before["pass"], after["pass"], after["detail"]))
    print("selftest:", "FAILED " + str(bad) if bad else "all checkers ok")
    return not bad


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "list":
        print(json.dumps([{"id": k, "cat": v[0], "lang": v[1], "quick": v[2], "prompt": v[3]} for k, v in TASKS.items()], ensure_ascii=False))
    elif cmd == "setup":
        TASKS[sys.argv[2]][4](sys.argv[3])
    elif cmd == "check":
        print(json.dumps(check(sys.argv[2], sys.argv[3])))
    elif cmd == "solve":
        TASKS[sys.argv[2]][6](sys.argv[3])
    elif cmd == "selftest":
        sys.exit(0 if selftest() else 1)
