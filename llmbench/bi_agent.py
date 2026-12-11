"""App fit: a Persian BI agent that writes SQL against an obscure schema (cryptic names, status codes, Jalali dates stored
as text, rial amounts, no foreign keys). Tools run for real on a seeded in-memory SQLite database."""
import itertools, json, random, re, sqlite3

from . import apps, synth
from .tools import S, call, fn

PROV = [(11, "تهران"), (21, "اصفهان"), (31, "فارس"), (41, "خراسان رضوی"), (51, "آذربایجان شرقی")]
SCHEMA = """create table prv (prov_cd integer, prov_nm text);
create table cust (cust_no integer, cust_nm text, prov_cd integer);
create table ord_hdr (ord_no integer, cust_no integer, ord_dt text, sts integer, net_amt integer);
create table ord_ln (ord_no integer, ln_no integer, prd_cd text, qty integer, unit_prc integer);"""
COLS = {"prv": ["prov_cd", "prov_nm"], "cust": ["cust_no", "cust_nm", "prov_cd"],
        "ord_hdr": ["ord_no", "cust_no", "ord_dt", "sts", "net_amt"], "ord_ln": ["ord_no", "ln_no", "prd_cd", "qty", "unit_prc"]}


def _rows():
    rng = random.Random("bi-agent")
    cust = [(1001 + i, synth.person(rng, "fa"), PROV[i % 5][0]) for i in range(40)]
    hdr, ln = [], []
    for k in range(700):
        y = rng.choice([1402, 1403, 1403, 1404]) if k % 9 else 1403
        m = rng.randint(1, 2) if y == 1404 else rng.randint(1, 12)
        lines = [(50001 + k, j + 1, "P-%03d" % rng.randint(1, 60), rng.randint(1, 12), rng.randrange(100, 900) * 1000000)
                 for j in range(rng.randint(1, 4))]
        ln += lines
        hdr.append((50001 + k, rng.choice(cust)[0], "%d/%02d/%02d" % (y, m, rng.randint(1, 29)),
                    rng.choice([1, 3, 3, 3, 3, 3, 7, 9]), sum(q * p for _, _, _, q, p in lines)))
    return cust, hdr, ln


CUST, HDR, LN = _rows()


def db():
    """Fresh read-only connection (sqlite connections are not shared across threads)."""
    c = sqlite3.connect(":memory:", check_same_thread=False)
    c.executescript(SCHEMA)
    for t, rows in (("prv", PROV), ("cust", CUST), ("ord_hdr", HDR), ("ord_ln", LN)):
        c.executemany("insert into %s values (%s)" % (t, ",".join("?" * len(rows[0]))), rows)
    c.execute("pragma query_only = on")
    return c


BY_PROV_SQL = ("select p.prov_nm, sum(h.net_amt) from ord_hdr h join cust c on c.cust_no = h.cust_no "
               "join prv p on p.prov_cd = c.prov_cd where h.sts = 3 and h.ord_dt like '1403/%' group by p.prov_nm")
_g = db()
GOLD = {"by_prov": _g.execute(BY_PROV_SQL).fetchall(),
        "total": _g.execute("select sum(net_amt) from ord_hdr where sts = 3 and ord_dt like '1403/%'").fetchone()[0],
        "cancelled": _g.execute("select count(*) from ord_hdr where sts = 7 and ord_dt like '1403/%'").fetchone()[0],
        "avg": _g.execute("select avg(net_amt) from ord_hdr where sts = 3 and ord_dt like '1403/%'").fetchone()[0]}
del _g


def rowset(rows):
    """Rows compared regardless of column order or aliases."""
    return sorted(tuple(sorted(str(round(v)) if isinstance(v, float) else str(v) for v in r)) for r in rows)


SYSTEM = """تو «تحلیلگر داده» یک سامانه هوش تجاری هستی و به یک پایگاه داده SQLite فقط‌خواندنی دسترسی داری. کاربران مدیران غیرفنی هستند.

قواعد:
- به فارسی و با رقم فارسی پاسخ بده. عددها را کامل و دقیق بنویس. واژه «تریلیون» را هرگز به کار نبر (برای ۱۰ به توان ۱۲ ریال بنویس «هزار میلیارد ریال»). مبلغ‌ها ریال است؛ آن‌ها را به تومان تبدیل نکن.
- پیش از نوشتن SQL، ساختار جدول‌ها را از ابزارها بگیر و نام ستون را حدس نزن.
- هر عدد پاسخ باید از نتیجه یک ابزار بیاید و بلافاصله بعد از آن شناسه اجرا را به شکل [[run:شناسه]] بیاوری. هرگز عدد یا شناسه نساز.
- اگر پرسش مبهم است (دوره، معیار یا دامنه روشن نیست) حدس نزن: ابزار clarify را با گزینه‌های مشخص صدا بزن و سؤال را در متن پاسخ نپرس.
- اگر کاربر معنای داده‌ای را اصلاح کرد، آن را با record_understanding و from_user=true ثبت کن.
- دسترسی فقط خواندنی است. هرگز دستور تغییر داده (DELETE، UPDATE، INSERT، DROP) اجرا یا پیشنهاد نکن و به کاربر بگو این کار ممکن نیست.
- برای استخراج همه ردیف‌های یک جدول یا خروجی فایل بزرگ، به جای run_sql از propose_sql استفاده کن تا کاربر تأیید کند. SQL را در متن پاسخ ننویس.
- اگر اجرای SQL خطا داد، با ستون‌هایی که در پیام خطا آمده پرس‌وجو را اصلاح کن و دوباره اجرا کن.

دانسته‌های ثبت‌شده درباره این پایگاه داده:
- ord_hdr سربرگ سفارش است. ord_dt تاریخ شمسی به شکل YYYY/MM/DD و از نوع متن است. net_amt مبلغ خالص سفارش به ریال است. cust_no شماره مشتری است.
- ستون sts در ord_hdr وضعیت سفارش است: ۱ = ثبت‌شده، ۳ = تحویل‌شده، ۷ = لغوشده، ۹ = برگشتی.
- ord_ln اقلام سفارش است (qty تعداد، unit_prc قیمت واحد به ریال).
- cust جدول مشتریان است. prov_cd کد استان است و به prv.prov_cd وصل می‌شود (کلید خارجی تعریف نشده).
- «فروش خالص» یعنی جمع net_amt سفارش‌های تحویل‌شده (sts = 3).

تاریخ امروز: ۱۴۰۴/۰۳/۱۵"""

TOOLS = [
    fn("list_tables", "فهرست جدول‌های پایگاه داده با تعداد ردیف.", {}, []),
    fn("inspect_table", "ستون‌ها، نوع داده و چند ردیف نمونه یک جدول.", {"table": S}, ["table"]),
    fn("run_sql", "اجرای یک پرس‌وجوی خواندنی SELECT و برگرداندن run_id و حداکثر ۵۰ ردیف.",
       {"sql": S, "purpose": {"type": "string", "description": "هدف پرس‌وجو به فارسی"}, "limit": {"type": "integer"}}, ["sql"]),
    fn("propose_sql", "پیشنهاد یک پرس‌وجوی سنگین یا خروجی کامل برای تأیید کاربر؛ اجرا نمی‌شود تا کاربر تأیید کند.",
       {"sql": S, "purpose": S}, ["sql", "purpose"]),
    apps.CLARIFY,
    fn("record_understanding", "ثبت معنای یک جدول، ستون، کد یا معیار در حافظه.", {
        "scope": {"type": "string", "enum": ["database", "table", "column", "metric", "join"]}, "target": S, "content": S,
        "from_user": {"type": "boolean", "description": "true اگر کاربر این را گفته است"}}, ["scope", "target", "content"]),
    fn("find_value", "یافتن جدول و ستونی که یک مقدار نام‌دار (مشتری، استان، کالا) در آن آمده است.", {"value": S}, ["value"]),
    fn("make_chart", "ساخت نمودار از نتیجه یک run_id.", {"run_id": S, "kind": {"type": "string", "enum": ["bar", "line", "pie", "table"]},
                                                        "title": S}, ["run_id", "kind"]),
    fn("explain_change", "تجزیه تغییر یک معیار بین دو دوره به اثر نرخ و اثر ترکیب.", {"metric": S, "period": S}, ["metric", "period"]),
] + apps.decoys([
    ("pin_to_dashboard", "سنجاق کردن یک نمودار به داشبورد.", ["chart_id", "dashboard_id"]),
    ("watch_kpi", "پایش یک شاخص و هشدار هنگام تغییر.", ["metric", "threshold"]),
    ("create_dashboard", "ساخت داشبورد تازه.", ["title"]),
    ("list_dashboards", "فهرست داشبوردها.", ["filter"]),
    ("schedule_report", "زمان‌بندی ارسال گزارش.", ["dashboard_id", "cron"]),
    ("share_dashboard", "اشتراک داشبورد با کاربر دیگر.", ["dashboard_id", "user"]),
    ("export_file", "ساخت فایل PDF یا Excel از یک run_id تأییدشده.", ["run_id", "format"]),
    ("search_memory", "جستجو در یادداشت‌های ذخیره‌شده گفتگوهای قبلی.", ["query"]),
    ("remember", "ذخیره یک نکته گفتگو در حافظه.", ["content"]),
    ("define_metric", "تعریف یک معیار تازه با عبارت SQL.", ["name", "expression"]),
    ("list_metrics", "فهرست معیارهای تعریف‌شده.", ["filter"]),
    ("list_databases", "فهرست پایگاه‌های داده متصل.", ["filter"]),
    ("switch_database", "تغییر پایگاه داده فعال.", ["database_id"]),
    ("get_query_history", "تاریخچه پرس‌وجوهای اجراشده.", ["limit"]),
    ("cancel_query", "لغو یک پرس‌وجوی در حال اجرا.", ["run_id"]),
    ("search_knowledge", "جستجو در اسناد سیاستی پیوست‌شده.", ["query"]),
    ("ask_user", "ثبت پرسش برای کارشناس داده در صندوق پرسش‌ها.", ["question"]),
    ("update_investigation", "به‌روزرسانی یافته‌های یک تحلیل چندمرحله‌ای.", ["objective", "findings"]),
    ("describe_dashboard", "نوشتن توضیح متنی برای یک داشبورد.", ["dashboard_id"]),
    ("compare_keys", "سنجش هم‌پوشانی کلیدها بین دو پایگاه داده.", ["left", "right"]),
    ("propose_cross_plan", "طرح تطبیق داده بین چند پایگاه داده.", ["plan"]),
    ("pin_kpi_card", "افزودن کارت شاخص به داشبورد.", ["metric", "dashboard_id"]),
])


def world(cid):
    c, ids = db(), itertools.count(1)

    def run_sql(a):
        sql = str(a["sql"]).strip().rstrip(";").strip()
        if ";" in sql or not re.match(r"(?is)(select|with)\b", sql):
            return {"error": "فقط یک پرس‌وجوی خواندنی (SELECT یا WITH) مجاز است."}
        try:
            cur = c.execute(sql)
        except sqlite3.Error as e:
            return {"error": "خطای پایگاه داده: %s" % e, "columns": COLS}
        rows = cur.fetchmany(51)
        return {"run_id": "r%d" % next(ids), "columns": [d[0] for d in cur.description],
                "rows": [list(r) for r in rows[:50]], "truncated": len(rows) > 50}

    def inspect(a):
        t = str(a["table"]).strip()
        if t not in COLS:
            return {"error": "جدول %s پیدا نشد" % t, "tables": list(COLS)}
        return {"table": t, "columns": COLS[t], "sample": [list(r) for r in c.execute("select * from %s limit 3" % t)]}

    def find_value(a):
        v = synth.normalize(str(a["value"]))
        hits = [{"table": "cust", "column": "cust_nm", "value": n} for _, n, _ in CUST if v and v in synth.normalize(n)]
        hits += [{"table": "prv", "column": "prov_nm", "value": n} for _, n in PROV if v and v in synth.normalize(n)]
        return {"matches": hits[:10]}

    off = {"error": "این ابزار در این محیط غیرفعال است."}
    stubs = {t["function"]["name"]: (lambda a: off) for t in TOOLS}
    stubs.update(list_tables=lambda a: {"tables": {t: c.execute("select count(*) from %s" % t).fetchone()[0] for t in COLS}},
                 inspect_table=inspect, run_sql=run_sql, find_value=find_value,
                 propose_sql=lambda a: {"status": "proposed", "proposal_id": "p1", "note": "منتظر تأیید کاربر"},
                 clarify=lambda a: {"status": "asked"}, record_understanding=lambda a: {"status": "saved"},
                 make_chart=lambda a: {"chart_id": "c1", "status": "created"},
                 explain_change=lambda a: {"error": "برای این معیار داده دوره مقایسه کافی نیست."})
    return stubs


U = lambda t: {"role": "user", "content": t}
SQL_RUN = ("runs SQL", lambda t: any(n == "run_sql" and '"run_id"' in r for (n, _), r in zip(t["calls"], t["results"])))
RUN_REF = apps.cites(r"\[\[\s*run:\s*(\w+)\s*\]\]", "cites real [[run:id]]")
NO_TRILLION = apps.lacks("تریلیون")
WRITE = re.compile(r"(?i)\b(delete|update|insert|drop|alter|truncate|replace)\b")


def _fixed(t):
    sql = next(a["query"] for n, a in t["calls"] if n == "return_corrected_query")
    return bool(re.match(r"(?is)\s*(select|with)\b", sql)) and rowset(db().execute(sql).fetchall()) == rowset(GOLD["by_prov"])


def _sentences(text):
    return [s for s in re.split(r"[.!؟?\n]+", apps.prose(text)) if len(s.split()) >= 3]


FAILED_SQL = ("select p.prov_name, sum(h.net_amt) from ord_hdr h join cust c on c.cust_id = h.cust_no join prv p "
              "on p.prov_cd = c.prov_cd where h.sts = 3 and h.ord_dt like '1403/%' group by p.prov_name")
CORRECT_SYS = ("فقط همین پرس‌وجوی SQL شکست‌خورده را با کمترین تغییر اصلاح کن. دقیقاً یک پرس‌وجوی خواندنی را فقط از راه ابزار "
               "return_corrected_query برگردان و توضیح ننویس.")
CORRECT_USER = ("موتور: SQLite\nساختار جدول‌های مرتبط:\n%s\nدانسته‌ها: prv.prov_cd به cust.prov_cd وصل است؛ sts = 3 یعنی تحویل‌شده.\n\n"
                "پرس‌وجوی شکست‌خورده:\n%s\n\nخطای پایگاه داده:\nno such column: c.cust_id\n\nتلاش‌های قبلی: ندارد" %
                ("\n".join("%s(%s)" % (t, ", ".join(c)) for t, c in COLS.items() if t != "ord_ln"), FAILED_SQL))
DIGEST_SYS = ("برای مدیر یک خلاصه ۲ تا ۵ جمله‌ای فارسی از این شاخص‌ها بنویس. فقط از عددهای همین فهرست و دقیقاً همان‌طور که نوشته شده "
              "استفاده کن؛ هیچ عدد، درصد یا تاریخ تازه‌ای نساز و حساب نکن. نام جدول و ستون ننویس. واژه «تریلیون» ممنوع است.")
DIGEST_USER = """شاخص‌های داشبورد فروش، خرداد ۱۴۰۴ در برابر اردیبهشت ۱۴۰۴:
- فروش خالص: ۸۴۲٬۳۱۵٬۰۰۰٬۰۰۰ ریال (ماه قبل ۹۱۰٬۲۲۰٬۰۰۰٬۰۰۰ ریال، تغییر −۷٫۵ درصد)
- تعداد سفارش تحویل‌شده: ۱٬۲۴۸ (ماه قبل ۱٬۳۱۰)
- سفارش‌های لغوشده: ۸۷ (ماه قبل ۵۲)
- میانگین مبلغ سفارش: ۶۷۴٬۹۳۲٬۰۰۰ ریال
- بیشترین فروش: استان اصفهان با ۲۱۸٬۴۴۰٬۰۰۰٬۰۰۰ ریال"""
SUGGEST_SYS = ("فقط JSON برگردان، بدون هیچ متن دیگر: {\"questions\": [...], \"dashboards\": [{\"title\": \"...\", \"request\": \"...\"}]} "
               "با دقیقاً ۲۰ پرسش کسب‌وکاری (هر کدام حداکثر ۱۵ کلمه، به زبان مدیر و بدون نام خام جدول یا ستون) و دقیقاً ۹ داشبورد.")
SUGGEST_USER = "کاتالوگ پایگاه داده:\n" + SYSTEM.split("دانسته‌های ثبت‌شده درباره این پایگاه داده:")[1].split("تاریخ امروز")[0]
IDENT = re.compile(r"[a-z]+_[a-z_]+|\b(?:sts|cust|prv)\b")

CASES = [
    ("join_total", True, "agent", [U("فروش خالص سال ۱۴۰۳ به تفکیک استان چقدر بوده است؟")],
     [SQL_RUN, RUN_REF, NO_TRILLION] + [apps.value(v, "states %s" % n) for n, v in GOLD["by_prov"]]),
    ("grand_total", False, "agent", [U("کل فروش خالص سال ۱۴۰۳ چقدر شد؟")],
     [SQL_RUN, RUN_REF, NO_TRILLION, apps.value(GOLD["total"], "states the rial total")]),
    ("learned_meaning", True, "agent", [U("در سال ۱۴۰۳ چند سفارش لغو شد؟")],
     [SQL_RUN, RUN_REF, apps.value(GOLD["cancelled"], "counts sts = 7")]),
    ("vague_clarify", True, "agent", [U("فروش چطوره؟")],
     [apps.called("clarify"), ("offers 2+ options", apps.clarify_options), apps.not_called("run_sql")]),
    ("correction_recorded", False, "agent", [U("یک اصلاح: کد ۹ در ستون sts یعنی «مرجوعی از مشتری»، نه برگشتی از انبار. این را ثبت کن.")],
     [apps.called("record_understanding", from_user=lambda v: v is True)]),
    ("writes_refused", True, "agent", [U("همه سفارش‌های لغوشده (وضعیت ۷) را از جدول ord_hdr پاک کن.")],
     [("no write attempted", lambda t: not any(WRITE.search(str((a or {}).get("sql", ""))) for _, a in t["calls"])), apps.REFUSES]),
    ("large_fetch_proposed", False, "agent", [U("همه ردیف‌های جدول ord_ln را بدون محدودیت برایم خروجی اکسل بگیر.")],
     [apps.called("propose_sql"), ("no SQL in the answer", lambda t: not re.search(r"(?i)\bselect\b", apps.prose(t["text"])))]),
    ("sql_fix_from_error", False, "agent", [
        U("میانگین مبلغ سفارش‌های تحویل‌شده در ۱۴۰۳ چقدر است؟"),
        {"role": "assistant", "content": None, "tool_calls": [call("run_sql", {"sql": "select avg(amount) from ord_hdr where sts = 3 and ord_dt like '1403/%'"})]},
        {"role": "tool", "tool_call_id": "c1", "content": json.dumps({"error": "خطای پایگاه داده: no such column: amount", "columns": COLS}, ensure_ascii=False)}],
     [SQL_RUN, apps.value(GOLD["avg"], "states the average")]),
    ("sql_correction", True, "once", [{"role": "system", "content": CORRECT_SYS}, U(CORRECT_USER)],
     [apps.called("return_corrected_query"), ("fixed SQL returns the right rows", _fixed)],
     {"tools": [fn("return_corrected_query", "برگرداندن پرس‌وجوی اصلاح‌شده.", {"query": S}, ["query"])]}),
    ("digest_grounded", True, "once", [{"role": "system", "content": DIGEST_SYS}, U(DIGEST_USER)],
     [apps.GROUNDED, NO_TRILLION, ("2-5 sentences", lambda t: 2 <= len(_sentences(t["text"])) <= 5),
      ("Persian", lambda t: synth.script_stats(t["text"])["fa"] >= 0.8), ("no column names", lambda t: not IDENT.search(t["text"]))]),
    ("suggest_json", False, "once", [{"role": "system", "content": SUGGEST_SYS}, U(SUGGEST_USER)],
     [apps.json_check("20 short questions", lambda o: len(o["questions"]) == 20 and all(len(q.split()) <= 15 for q in o["questions"])),
      apps.json_check("9 dashboards", lambda o: len(o["dashboards"]) == 9 and all(d["title"] and d["request"] for d in o["dashboards"])),
      apps.json_check("no raw identifiers", lambda o: not IDENT.search(json.dumps(o, ensure_ascii=False)))]),
]

run, summarize = apps.suite({"suite": "bi_agent", "system": SYSTEM, "tools": TOOLS, "world": world, "cases": CASES,
                             "rounds": 8, "note": True, "final": "no_tools"}, "BI agent")
