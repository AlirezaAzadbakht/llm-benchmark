"""General intelligence: MMLU-Pro (knowledge+reasoning), SuperGPQA hard (graduate level), Global-MMLU EN vs FA (Persian gap)."""
import json, os, re

from . import synth
from .client import APIError

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
# file, full n, quick n
SETS = {"mmlu_pro": ("mmlu_pro.jsonl", 420, 70), "supergpqa": ("supergpqa.jsonl", 400, 60),
        "gmmlu_en": ("gmmlu_en.jsonl", 300, 60), "gmmlu_fa": ("gmmlu_fa.jsonl", 300, 60)}
MCQ = ("Answer the following multiple choice question. Think step by step, briefly, then finish with a final line "
       "of the form 'Answer: X' where X is the letter of the correct option.\n\n%s\n\n%s")
MCQ_FA = ("به پرسش چندگزینه‌ای زیر پاسخ بده. کوتاه و گام‌به‌گام فکر کن و در خط آخر دقیقاً به شکل 'Answer: X' بنویس "
          "که X حرف گزینه درست است.\n\n%s\n\n%s")


def load(name, quick):
    f, n, qn = SETS[name]
    path = os.path.join(DATA, f)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        rows = [json.loads(l) for l in fh if l.strip()]
    return rows[: qn if quick else n]


def mcq_letter(text, n_opts):
    letters = "ABCDEFGHIJ"[:n_opts]
    t = synth.normalize(text).upper()
    m = re.findall(r"ANSWER\s*(?:IS)?\s*[:：]?\s*\**\(?([A-J])\b", t)
    if m:
        return m[-1]
    m = re.findall(r"\b([%s])\b" % letters, t.splitlines()[-1] if t.strip() else "")
    return m[-1] if m else None


def run(ctx):
    def one(case):
        name, row = case
        opts = "\n".join("%s. %s" % ("ABCDEFGHIJ"[i], o) for i, o in enumerate(row["options"]))
        prompt = (MCQ_FA if name == "gmmlu_fa" else MCQ) % (row["question"], opts)
        try:
            r = ctx.client.chat([{"role": "user", "content": prompt}], max_tokens=ctx.max_tokens)
        except APIError as e:
            return {"set": name, "ok": False, "error": str(e)[:200]}
        got = mcq_letter(r["text"], len(row["options"]))
        ok = got == row["answer"]
        deg = synth.degenerate(r["text"])
        return {"set": name, "ok": ok, "got": got, "want": row["answer"], "degenerate": deg, "cut": r["finish"] == "length",
                "cat": row.get("category") or row.get("subject"), "reply": "" if ok and not deg else r["text"][-2000:]}

    cases = []
    for name in SETS:
        rows = load(name, ctx.quick)
        if not rows:
            ctx.log("evals", "missing data/%s (run make vendor)" % SETS[name][0])
        cases += [("%s:%s" % (name, r["id"]), (name, r)) for r in rows]
    ctx.map("evals", cases, one)


LABEL = {"mmlu_pro": "MMLU-Pro (knowledge + reasoning)", "supergpqa": "SuperGPQA hard (graduate-level, 10 options)",
         "gmmlu_en": "Global-MMLU English", "gmmlu_fa": "Global-MMLU Persian (same questions)"}


def summarize(items, meta):
    rows, md = [], ["| set | accuracy (95% CI) | hit max_tokens | repetition loops |", "|---|---|---|---|"]
    acc = {}
    for name in SETS:
        g = [i for i in items if i["set"] == name]
        if not g:
            continue
        k, cut = sum(1 for i in g if i["ok"]), sum(1 for i in g if i.get("cut"))
        acc[name] = k / len(g)
        # a reply cut at max_tokens counts as wrong: show it so a budget-limited score isn't read as a weaker model
        rows.append(("evals." + name, LABEL[name], synth.pct(k, len(g)) + (", %d cut" % cut if cut else ""), acc[name]))
        md.append("| %s | %s | %d | %d |" % (name, synth.pct(k, len(g)), sum(1 for i in g if i.get("cut")),
                                            sum(1 for i in g if i.get("degenerate"))))
    if "gmmlu_en" in acc and "gmmlu_fa" in acc:
        gap = acc["gmmlu_fa"] - acc["gmmlu_en"]
        rows.append(("evals.fa_gap", "Persian vs English gap (Global-MMLU)", "%+.1f points" % (100 * gap), gap))
    for name in ("mmlu_pro", "supergpqa"):
        mp = [i for i in items if i["set"] == name]
        if mp:
            md += ["", "%s by category:" % LABEL[name], "", "| category | accuracy |", "|---|---|"]
            for c in sorted(set(i["cat"] or "?" for i in mp)):
                g = [i for i in mp if (i["cat"] or "?") == c]
                md.append("| %s | %d/%d |" % (c, sum(1 for i in g if i["ok"]), len(g)))
    return rows, "\n".join(md)
