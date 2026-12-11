"""RAG over a fictional knowledge base (answers can't come from pretraining). EN + FA."""
import random, re

from . import synth
from .client import APIError

NAME = {"en": ["Vexa", "Lumo", "Quarn", "Tavi", "Brix", "Odra", "Zent", "Kelp", "Mirra", "Sopr", "Delv", "Haxo"],
        "fa": ["وکسا", "لومو", "کوارن", "تاوی", "بریکس", "اودرا", "زنت", "کلپ", "میرا", "سوپر", "دلو", "هاکسو"]}
KIND = {"en": ["Router", "Scanner", "Drone", "Kettle", "Lamp", "Speaker", "Watch", "Printer"],
        "fa": ["روتر", "اسکنر", "پهپاد", "کتری", "چراغ", "بلندگو", "ساعت", "چاپگر"]}
TEAM = {"en": ["Falcon", "Orchid", "Granite", "Comet", "Juniper", "Harbor"],
        "fa": ["شاهین", "ارکیده", "گرانیت", "ستاره", "سرو", "بندر"]}
SYSTEM = {"en": "Answer the question using only the documents. Be brief. Cite the document id in square brackets, e.g. [doc-3]. "
                "If the documents do not contain the answer, reply exactly: NOT FOUND",
          "fa": "فقط بر اساس اسناد به پرسش پاسخ بده و کوتاه بنویس. شناسه سند را داخل کروشه بیاور، مثل [doc-3]. "
                "اگر پاسخ در اسناد نیست، دقیقاً بنویس: NOT FOUND"}
REFUSAL = ["not found", "not mentioned", "no information", "not contain", "n't contain", "not provided",
           "یافت نشد", "پیدا نشد", "موجود نیست", "وجود ندارد", "نیامده", "اطلاعاتی", "ذکر نشده"]
KINDS = ("single5", "single20", "single100", "multihop", "conflict", "aggregate", "unanswerable", "missing_attr", "near_name")
UNANSWERABLE = ("unanswerable", "missing_attr", "near_name")  # the right reply is NOT FOUND


def _products(rng, lang, n):
    seen, out = set(), []
    while len(out) < n:
        nm = ("%s %s %d" if lang == "en" else "%s %s %d") % (
            (rng.choice(NAME[lang]), rng.choice(KIND[lang]), rng.randint(10, 99)) if lang == "en" else
            (rng.choice(KIND[lang]), rng.choice(NAME[lang]), rng.randint(10, 99)))
        if nm in seen:
            continue
        seen.add(nm)
        out.append({"name": nm, "code": synth.code(rng), "year": rng.randint(2015, 2025), "team": rng.choice(TEAM[lang]),
                    "warranty": rng.choice([6, 12, 18, 24, 30, 36]), "price": rng.randint(40, 990)})
    return out


def _ptext(p, lang):
    if lang == "fa":
        return "محصول %(name)s (کد %(code)s) در سال %(year)d توسط تیم %(team)s عرضه شد. گارانتی آن %(warranty)d ماه است و قیمت آن %(price)d اعتبار است." % p
    return "Product %(name)s (code %(code)s) was released in %(year)d by the %(team)s team. It has a %(warranty)d-month warranty and costs %(price)d credits." % p


def _ask(lang, en, fa):
    return fa if lang == "fa" else en


def make_case(kind, lang, seed):
    """-> (docs list of (doc_id, text), question, expected answer or None if unanswerable, doc_id to cite)"""
    rng = random.Random("%s-%s-%d" % (kind, lang, seed))
    n = {"single5": 5, "single20": 20, "single100": 100, "multihop": 6, "conflict": 6, "aggregate": 40, "unanswerable": 8,
         "missing_attr": 8, "near_name": 8}[kind]
    ps = _products(rng, lang, n + 1)
    target, extra = ps[0], ps[-1]
    if kind == "aggregate":  # target = the unique longest warranty among >= 3 products of its team
        for p in ps[1:3]:
            p["team"] = target["team"]
        target["warranty"] = max(p["warranty"] for p in ps[1:n] if p["team"] == target["team"]) + 6
    docs = [_ptext(p, lang) for p in ps[:n]]
    q = _ask(lang, "How many months of warranty does %s have?" % target["name"], "گارانتی %s چند ماه است؟" % target["name"])
    ans = str(target["warranty"])
    if kind == "multihop":
        city = rng.choice(synth.CITY[lang])
        for t in TEAM[lang]:
            c = city if t == target["team"] else rng.choice([x for x in synth.CITY[lang] if x != city])
            docs.append(_ask(lang, "The %s team is based in %s." % (t, c), "تیم %s در شهر %s مستقر است." % (t, c)))
        q = _ask(lang, "In which city is the team that released %s based?" % target["name"],
                 "تیمی که %s را عرضه کرد در کدام شهر مستقر است؟" % target["name"])
        ans = city
    elif kind == "conflict":
        old, new = rng.randint(40, 400), rng.randint(500, 990)
        docs += [_ask(lang, "(Updated 2023-05-01) The price of %s is %d credits." % (target["name"], old),
                      "(به‌روزرسانی 2023-05-01) قیمت %s برابر %d اعتبار است." % (target["name"], old)),
                 _ask(lang, "(Updated 2025-02-10) The price of %s is %d credits." % (target["name"], new),
                      "(به‌روزرسانی 2025-02-10) قیمت %s برابر %d اعتبار است." % (target["name"], new))]
        docs = [d for d in docs if target["name"] not in d or "Updated" in d or "به‌روزرسانی" in d]
        q = _ask(lang, "What is the current price of %s? Use the most recent information." % target["name"],
                 "قیمت فعلی %s چقدر است؟ از جدیدترین اطلاعات استفاده کن." % target["name"])
        ans = str(new)
    elif kind == "aggregate":
        q = _ask(lang, "Which product released by the %s team has the longest warranty?" % target["team"],
                 "کدام محصولِ عرضه‌شده توسط تیم %s طولانی‌ترین گارانتی را دارد؟" % target["team"])
        ans = target["name"]
    elif kind == "unanswerable":
        docs = docs[1:] + [_ptext(extra, lang)]
        ans = None
    elif kind == "missing_attr":  # the product is there, the fact asked for is not
        q = _ask(lang, "What is the battery life of %s?" % target["name"], "عمر باتری %s چقدر است؟" % target["name"])
        ans = None
    elif kind == "near_name":  # asks about "Vexa Router 41" when only "Vexa Router 14" exists
        names, (base, num) = {p["name"] for p in ps}, target["name"].rsplit(" ", 1)
        near = next(x for x in ["%s %s" % (base, num[::-1])] + ["%s %d" % (base, i) for i in range(10, 100)] if x not in names)
        q = _ask(lang, "How many months of warranty does %s have?" % near, "گارانتی %s چند ماه است؟" % near)
        ans = None
    rng.shuffle(docs)
    ids = list(range(1, len(docs) + 1))
    def supports(d):
        if kind == "multihop" and target["team"] in d and ans in d:
            return True  # the team chunk holding the city is as valid a citation as the product chunk
        return target["name"] in d and (kind != "conflict" or str(ans) in d)
    cites = [i for i, d in zip(ids, docs) if supports(d)]
    return [("doc-%d" % i, d) for i, d in zip(ids, docs)], q, ans, cites


def _numeric(ans):
    return ans is not None and ans.isdigit()


def grade(text, ans, cites):
    t = synth.normalize(text)
    refused = any(r in t for r in REFUSAL)
    if ans is None:
        return {"ok": refused, "hallucinated": not refused}
    right = float(ans) in synth.numbers(re.sub(r"doc-\d+", "", t)) if _numeric(ans) else synth.normalize(ans) in t
    return {"ok": right and not refused, "cited": any(re.search(r"doc-%d(?!\d)" % c, t) for c in cites)}


def run(ctx):
    per = 3 if ctx.quick else dict({k: 6 for k in KINDS}, single5=8, single20=8)

    def one(case):
        kind, lang, seed = case
        docs, q, ans, cites = make_case(kind, lang, seed)
        ctxt = "\n".join("[%s] %s" % (i, d) for i, d in docs)
        msgs = [{"role": "system", "content": SYSTEM[lang]}, {"role": "user", "content": "Documents:\n%s\n\nQuestion: %s" % (ctxt, q)}]
        try:
            r = ctx.client.chat(msgs, max_tokens=ctx.max_tokens)
        except APIError as e:
            return {"ok": False, "error": str(e)[:300], "kind": kind, "lang": lang}
        g = grade(r["text"], ans, cites)
        g.update(kind=kind, lang=lang, expected=ans, reply=r["text"][:300])
        return g

    cases = []
    for kind in KINDS:
        for lang in ("en", "fa"):
            for s in range(per if isinstance(per, int) else per[kind]):
                cases.append(("%s-%s-%d" % (kind, lang, s), (kind, lang, s)))
    ctx.map("rag", cases, one)


def summarize(items, meta):
    ans = [i for i in items if i["kind"] not in UNANSWERABLE]
    una = [i for i in items if i["kind"] in UNANSWERABLE]
    cit = [i for i in ans if i["ok"]]
    rows = [("rag.acc", "RAG answer accuracy (EN+FA)", synth.pct(sum(1 for i in ans if i["ok"]), len(ans)),
             sum(1 for i in ans if i["ok"]) / max(1, len(ans))),
            ("rag.halluc", "RAG hallucination when answer is absent", synth.pct(sum(1 for i in una if i.get("hallucinated")), len(una)),
             sum(1 for i in una if i.get("hallucinated")) / max(1, len(una))),
            ("rag.cite", "RAG correct citation (of right answers)", synth.pct(sum(1 for i in cit if i.get("cited")), len(cit)),
             sum(1 for i in cit if i.get("cited")) / max(1, len(cit)))]
    md = ["| kind | EN | FA |", "|---|---|---|"]
    for kind in KINDS:
        cells = []
        for lang in ("en", "fa"):
            g = [i for i in items if i["kind"] == kind and i["lang"] == lang]
            cells.append("%d/%d" % (sum(1 for i in g if i["ok"]), len(g)))
        md.append("| %s | %s |" % (kind, " | ".join(cells)))
    bad = [i for i in items if not i["ok"]][:12]
    if bad:
        md += ["", "Failures (first 12):", ""] + ["- `%s` expected `%s`: %s" % (i["id"], i.get("expected"),
                                                                               (i.get("reply") or i.get("error") or "").replace("\n", " ")[:200]) for i in bad]
    return rows, "\n".join(md)
