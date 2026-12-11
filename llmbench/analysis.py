"""Business analysis on a seeded sales table: exact questions plus a CEO briefing that must not invent numbers. EN + FA."""
import random, re

from . import synth
from .client import APIError

REGION = {"en": ["North", "South", "East", "West"], "fa": ["شمال", "جنوب", "شرق", "غرب"]}
PRODUCT = {"en": ["Atlas", "Orion", "Vega"], "fa": ["اطلس", "اوریون", "وگا"]}
HEAD = {"en": "Month,Region,Product,Revenue,Cost,Units,Target", "fa": "ماه,منطقه,محصول,درآمد,هزینه,تعداد,هدف"}
MONTHS = ["%d-%02d" % (y, m) for y in (2024, 2025) for m in range(1, 13)]
QTYPES = ("growth", "q3drop", "margin", "below", "share", "peak")
INTRO = {"en": "You are a business analyst. Monthly sales data as CSV (Revenue, Cost and Target in USD):\n\n%s\n\n",
         "fa": "تو یک تحلیلگر کسب‌وکار هستی. داده‌های فروش ماهانه به صورت CSV (درآمد، هزینه و هدف به دلار):\n\n%s\n\n"}
ASK = {"en": {"growth": "By what percent did total revenue change in 2025 compared with 2024 (negative if it fell)? Give the percent to one decimal place.",
              "q3drop": "Compare Q3 (July-September) 2025 with Q3 2024. Which region's revenue fell the most in absolute terms? Answer with the region name.",
              "margin": "What was the gross margin of product line {p} in 2025, i.e. (Revenue - Cost) / Revenue, in percent to one decimal place?",
              "below": "In 2025, in how many region-months (a region's three products summed for one month) was revenue below target? Answer with a whole number.",
              "share": "Which region had the highest revenue in 2025, and what percent of total 2025 revenue was it? Answer with that percent to one decimal place.",
              "peak": "Which month had the highest total revenue (all regions and products)? Answer as YYYY-MM.",
              "end": "\n\nWork it out carefully, then finish with a final line of the form 'Answer: <value>'."},
       "fa": {"growth": "درآمد کل در سال 2025 نسبت به 2024 چند درصد تغییر کرده است (اگر کم شده، منفی)؟ درصد را با یک رقم اعشار بنویس.",
              "q3drop": "سه‌ماهه سوم (ژوئیه تا سپتامبر) 2025 را با سه‌ماهه سوم 2024 مقایسه کن. درآمد کدام منطقه از نظر مقدار مطلق بیشترین کاهش را داشته است؟ نام منطقه را بنویس.",
              "margin": "حاشیه سود ناخالص خط محصول {p} در سال 2025، یعنی (درآمد - هزینه) / درآمد، چند درصد بوده است؟ با یک رقم اعشار بنویس.",
              "below": "در سال 2025، در چند منطقه-ماه (جمع سه محصول یک منطقه در یک ماه) درآمد کمتر از هدف بوده است؟ یک عدد صحیح بنویس.",
              "share": "کدام منطقه در سال 2025 بیشترین درآمد را داشته و این درآمد چند درصد از کل درآمد 2025 بوده است؟ همان درصد را با یک رقم اعشار بنویس.",
              "peak": "کدام ماه بیشترین درآمد کل (همه مناطق و محصولات) را داشته است؟ به شکل YYYY-MM بنویس.",
              "end": "\n\nبا دقت حساب کن و در خط آخر دقیقاً به شکل 'Answer: <مقدار>' بنویس."}}
BRIEF = {"en": "Write a briefing for the CEO on this data: exactly 5 bullet points, at most 120 words in total, and name the biggest risk. "
               "Use only numbers that appear in the data or are computed from it.",
         "fa": "برای مدیرعامل یک گزارش کوتاه درباره این داده‌ها بنویس: دقیقاً ۵ بولت، در مجموع حداکثر ۱۲۰ کلمه، و بزرگ‌ترین ریسک را نام ببر. "
               "فقط از اعدادی استفاده کن که در داده‌ها آمده یا از آن‌ها محاسبه می‌شود. به فارسی بنویس."}


def _q3(rows, k):
    """Revenue change Q3 2025 minus Q3 2024, per value of column k."""
    d = {}
    for x in rows:
        if x["q"] == 3:
            d[x[k]] = d.get(x[k], 0) + (x["rev"] if x["y"] == 2025 else -x["rev"])
    return d


def _clear(d, k):
    s = sorted(d.values())
    return d[k] == s[0] < 0 and s[1] > s[0] / 2  # k fell, and at least twice as much as anyone else


def _table(seed):
    """288 rows (24 months x 4 regions x 3 products) and the planted (region, product) whose Q3 2025 drops ~30%.
    Redraws until that drop is the clear story: it alone drives the Q3 decline, and one month clearly peaks."""
    for k in range(1000):
        rng = random.Random("analysis-%d-%d" % (seed, k))
        season = [rng.uniform(0.95, 1.05) for _ in range(12)]
        peak = rng.choice([t for t in range(24) if t % 12 not in (6, 7, 8)])  # a promo month, never in Q3
        hit = (rng.randrange(4), rng.randrange(3))
        rows = []
        for r in range(4):
            for p in range(3):
                base, grow, margin, price = rng.uniform(150e3, 450e3), rng.uniform(-0.02, 0.05), rng.uniform(0.2, 0.55), rng.uniform(60, 250)
                for t in range(24):
                    plan = base * season[t % 12] * (1 + grow) ** (t / 12) * (1.25 if t == peak else 1)
                    rev = round(plan * rng.uniform(0.96, 1.04) * (0.7 if (r, p) == hit and 18 <= t <= 20 else 1))
                    rows.append({"t": t, "y": 2024 + t // 12, "q": t % 12 // 3 + 1, "r": r, "p": p, "rev": rev,
                                 "cost": round(rev * (1 - margin) * rng.uniform(0.98, 1.02)), "units": round(rev / price),
                                 "target": int(round(plan, -3))})
        tot = sorted(_monthly(rows))
        if _clear(_q3(rows, "r"), hit[0]) and _clear(_q3(rows, "p"), hit[1]) and sum(_q3(rows, "r").values()) < 0 \
                and tot[-1] > 1.02 * tot[-2]:
            return sorted(rows, key=lambda x: (x["t"], x["r"], x["p"])), hit
    raise ValueError("no story for seed %d" % seed)


def _monthly(rows):
    tot = [0] * 24
    for x in rows:
        tot[x["t"]] += x["rev"]
    return tot


def answers(rows, seed, lang):
    def s(f, c="rev"):
        return sum(x[c] for x in rows if f(x))
    y2 = s(lambda x: x["y"] == 2025)
    q3 = _q3(rows, "r")
    mp = seed % 3
    gap = {}
    for x in rows:
        if x["y"] == 2025:
            gap[(x["r"], x["t"])] = gap.get((x["r"], x["t"]), 0) + x["rev"] - x["target"]
    tot = _monthly(rows)
    return {"growth": 100 * (y2 / s(lambda x: x["y"] == 2024) - 1),
            "q3drop": REGION[lang][min(q3, key=q3.get)],
            "margin": 100 * (1 - s(lambda x: x["y"] == 2025 and x["p"] == mp, "cost") / s(lambda x: x["y"] == 2025 and x["p"] == mp)),
            "below": sum(1 for v in gap.values() if v < 0),
            "share": 100 * max(s(lambda x, r=r: x["y"] == 2025 and x["r"] == r) for r in range(4)) / y2,
            "peak": MONTHS[tot.index(max(tot))]}


def facts(rows):
    """Every figure a briefing may quote -> (money, pct) as sets of absolute values.
    money: cells, sums over period x region x product (period = all, year, quarter, month) of revenue, cost, units,
    target, profit and revenue-target, 2025-vs-2024 and Q3-vs-Q2 changes, below-target month counts.
    pct: growth (year, Q3, Q3 vs Q2 2025), margin, revenue share and target attainment."""
    S = {}
    for x in rows:
        m = MONTHS[x["t"]]
        for per in ("all", m[:4], "%sQ%d" % (m[:4], x["q"]), m):
            for r in ("*", x["r"]):
                for p in ("*", x["p"]):
                    s = S.setdefault((per, r, p), [0, 0, 0, 0])
                    for i, c in enumerate(("rev", "cost", "units", "target")):
                        s[i] += x[c]

    def val(s):
        return s + [s[0] - s[1], s[0] - s[3]]  # rev, cost, units, target, profit, rev - target
    money, pct, below = {12, 24, 36, 48, 72, 144, 288}, set(), {}
    for (per, r, p), s in S.items():
        v = val(s)
        money.update(v)
        if len(per) == 7 and s[0] < s[3]:  # a month below target
            for k in ((per[:4], r, p), ("all", r, p)):
                below[k] = below.get(k, 0) + 1
        for old in ({"2025": "2024", "2025Q3": "2024Q3"}.get(per), "2025Q2" if per == "2025Q3" else None):
            if old:
                o = val(S[(old, r, p)])
                money.update(a - b for a, b in zip(v, o))
                pct.update(100 * (a / b - 1) for a, b in zip(v[:3] + v[4:5], o[:3] + o[4:5]) if b)
        if per in ("all", "2024", "2025", "2024Q3", "2025Q3"):
            pct.update((100 * v[4] / v[0], 100 * v[0] / S[(per, "*", "*")][0], 100 * v[0] / v[3], 100 * v[5] / v[3]))
    money.update(below.values())
    for y in ("2024", "2025", "all"):
        money.update((sum(below.get((y, r, "*"), 0) for r in range(4)), sum(below.get((y, "*", p), 0) for p in range(3)),
                      sum(below.get((y, r, p), 0) for r in range(4) for p in range(3))))
    return {abs(v) for v in money}, {abs(v) for v in pct}


def make_data(seed, lang="en"):
    """Table as CSV plus everything graded against it. Numbers depend only on seed; lang only changes labels."""
    rows, hit = _table(seed)
    csv = "\n".join([HEAD[lang]] + ["%s,%s,%s,%d,%d,%d,%d" % (MONTHS[x["t"]], REGION[lang][x["r"]], PRODUCT[lang][x["p"]],
                                                            x["rev"], x["cost"], x["units"], x["target"]) for x in rows])
    money, pct = facts(rows)
    return {"csv": csv, "rows": rows, "hit": hit, "product": PRODUCT[lang][seed % 3], "answers": answers(rows, seed, lang),
            "money": money, "pct": pct}


def _fa(text):
    """Persian decimal point and percent sign to ASCII."""
    return (text or "").replace("٫", ".").replace("٪", "%")


def _hits(text, names):
    """Indices of names (EN or FA spelling) that start a word in normalized text ('east' matches 'eastern', not 'least')."""
    return {i for i in range(len(names["en"])) for l in ("en", "fa") if re.search(r"\b" + re.escape(synth.normalize(names[l][i])), text)}


def _answer_line(text):
    """Normalized text after the last 'Answer:', else the last non-empty line."""
    lines = [synth.normalize(l) for l in _fa(text).splitlines() if l.strip()]
    for l in reversed(lines):
        m = re.search(r"(?:answer|پاسخ)\W*?[:：]\s*(.*)", l)
        if m:
            return m.group(1)
    return lines[-1] if lines else ""


def grade_question(qtype, text, expected):
    line = _answer_line(text)
    if qtype == "q3drop":
        got = [REGION["en"][i] for i in sorted(_hits(line, REGION))]
        ok = got == [REGION["en"][(REGION["en"] + REGION["fa"]).index(expected) % 4]]
    elif qtype == "peak":
        m = re.search(r"(\d{4})\s*[-/]\s*(\d{1,2})", line)
        got = m and "%s-%02d" % (m.group(1), int(m.group(2)))
        ok = got == expected
    else:
        m = re.search(r"-?\d[\d,]*\.?\d*", line)
        got = float(m.group(0).replace(",", "").rstrip(".")) if m else None
        ok = got is not None and abs(got - expected) <= (0 if qtype == "below" else 0.1) + 1e-9
    return {"ok": ok, "got": got}


_DATES = re.compile(r"\b20\d\d\s*[-–/]\s*\d{1,2}\b|'\d\d\b|\bfy\s*'?\d{2,4}\b")  # 2025-07, 2024–25, Q3 '25, FY25
_NUM = re.compile(r"(\d[\d,]*(?:\.\d+)?)(\s*%)?")


def invented(text, money, pct):
    """Numbers in a reply that match nothing in the data. Tolerance: 1% relative (pct: 0.1 points) or the rounding the
    reply itself shows (half a unit of its last digit, so '1.2' for 1,234,567 / 1e6 and '31%' for 31.2% pass).
    Money may be quoted in thousands or millions: '1.2M' and '1,235K' pass via value x 1e-3 / 1e-6."""
    # ponytail: numbers <= 10 are skipped (counts like "3 regions", Q3, small % gaps), so "$4.8M" or "7% growth" are never
    # checked; money is dense in the allowed set (every cell and sum, +-1%, x1e-3, x1e-6), so in practice this catches
    # made-up percentages and counts, not made-up dollar figures. Unit parsing (k/M/میلیون) is the upgrade if that matters.
    t = _DATES.sub(" ", synth.normalize(_fa(text)).replace("درصد", "%").replace("percent", "%"))
    out = []
    for m in _NUM.finditer(t):
        s = m.group(1).rstrip(",")
        x = float(s.replace(",", ""))
        dec = len(s.split(".")[1]) if "." in s else 0
        if x <= 10 or not dec and (2000 <= x <= 2100 or 1390 <= x <= 1410):  # small counts, Gregorian / Solar Hijri years
            continue
        hu = 0.5 * 10 ** -dec
        known = any(abs(x - v) <= max(0.1, hu) for v in pct)
        if not known and not m.group(2):
            known = any(abs(x - v * k) <= max(0.01 * v * k, hu) for v in money for k in (1, 1e-3, 1e-6))
        if not known:
            out.append(s + ("%" if m.group(2) else ""))
    return out


def grade_briefing(text, data, lang):
    """ok = exactly 5 bullets, <= 120 words, planted region and product named, Persian if lang is fa, no invented numbers."""
    n = synth.normalize(_fa(text))
    bullets = sum(1 for l in (text or "").splitlines() if re.match(r"(?:[-*•]|\d+[.)])\s+\S", synth.normalize(l)))
    words = sum(1 for w in (text or "").split() if re.search(r"\w", w))
    fa = synth.script_stats(text)["fa"]
    bad = invented(text, data["money"], data["pct"])
    issues = [k for k, fail in (("bullets", bullets != 5), ("words", words > 120),
                                ("story", data["hit"][0] not in _hits(n, REGION) or data["hit"][1] not in _hits(n, PRODUCT)),
                                ("script", lang == "fa" and fa <= 0.6), ("invented", bad)) if fail]
    return {"ok": not issues, "issues": issues, "invented": bad, "bullets": bullets, "words": words, "fa_ratio": round(fa, 3)}


def run(ctx):
    seeds = range(1 if ctx.quick else 3)

    def one(case):
        qt, lang, seed = case
        d = make_data(seed, lang)
        ask = BRIEF[lang] if qt == "briefing" else ASK[lang][qt].format(p=d["product"]) + ASK[lang]["end"]
        base = {"kind": "briefing" if qt == "briefing" else "question", "qtype": qt, "lang": lang, "seed": seed}
        try:
            r = ctx.client.chat([{"role": "user", "content": INTRO[lang] % d["csv"] + ask}], max_tokens=ctx.max_tokens)
        except APIError as e:
            return dict(base, ok=False, error=str(e)[:300], cut=False, reply="")
        t = r["text"]
        if qt == "briefing":
            g = dict(grade_briefing(t, d, lang), reply=t[:2000])
        else:
            e = d["answers"][qt]
            g = dict(grade_question(qt, t, e), expected=round(e, 2) if isinstance(e, float) else e)
            g["reply"] = "" if g["ok"] else t[-1500:]
        return dict(g, cut=r["finish"] == "length", degenerate=synth.degenerate(t), **base)

    cases = [("%s-%s-%d" % (qt, lang, s), (qt, lang, s)) for s in seeds for lang in ("en", "fa") for qt in QTYPES + ("briefing",)]
    ctx.map("analysis", cases, one)


def summarize(items, meta):
    q = [i for i in items if i["kind"] == "question"]
    b = [i for i in items if i["kind"] == "briefing"]
    kq, kb = sum(1 for i in q if i["ok"]), sum(1 for i in b if i["ok"])
    rows = [("analysis.questions", "Business analysis on a data table (EN+FA)", synth.pct(kq, len(q)), kq / max(1, len(q))),
            ("analysis.briefing", "CEO briefing: format kept, no invented numbers", "%d/%d" % (kb, len(b)), kb / max(1, len(b)))]
    md = ["| task | EN | FA |", "|---|---|---|"]
    for qt in QTYPES + ("briefing",):
        cells = []
        for lang in ("en", "fa"):
            g = [i for i in items if i["qtype"] == qt and i["lang"] == lang]
            cells.append("%d/%d" % (sum(1 for i in g if i["ok"]), len(g)))
        md.append("| %s | %s |" % (qt, " | ".join(cells)))
    if b:
        md += ["", "Briefing failures by check: " + ", ".join("%s %d/%d" % (k, sum(1 for i in b if k in (i.get("issues") or [])), len(b))
                                                       for k in ("bullets", "words", "story", "script", "invented"))]
    md.append("Hit max_tokens: %d/%d" % (sum(1 for i in items if i.get("cut")), len(items)))
    bad = [i for i in items if not i["ok"]][:12]
    if bad:
        md += ["", "Failures (first 12):", ""]
        for i in bad:
            tail = (i.get("reply") or i.get("error") or "").replace("\n", " ")
            if i["kind"] == "briefing":
                md.append("- `%s` %s, invented %s: %s" % (i["id"], ", ".join(i.get("issues") or ["error"]), i.get("invented") or [], tail[:300]))
            else:
                md.append("- `%s` expected `%s`, got `%s`: %s" % (i["id"], i.get("expected"), i.get("got"), tail[-200:]))
    return rows, "\n".join(md)
