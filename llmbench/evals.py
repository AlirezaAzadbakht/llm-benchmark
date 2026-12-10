"""General intelligence: MMLU-Pro (knowledge+reasoning), GSM8K (math), Global-MMLU EN vs FA (Persian gap)."""
import json, os, re

from . import synth
from .client import APIError

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
# file, full n, quick n
SETS = {"mmlu_pro": ("mmlu_pro.jsonl", 420, 70), "gsm8k": ("gsm8k.jsonl", 250, 50),
        "gmmlu_en": ("gmmlu_en.jsonl", 300, 60), "gmmlu_fa": ("gmmlu_fa.jsonl", 300, 60)}
MCQ = ("Answer the following multiple choice question. Think step by step, briefly, then finish with a final line "
       "of the form 'Answer: X' where X is the letter of the correct option.\n\n%s\n\n%s")
MCQ_FA = ("به پرسش چندگزینه‌ای زیر پاسخ بده. کوتاه و گام‌به‌گام فکر کن و در خط آخر دقیقاً به شکل 'Answer: X' بنویس "
          "که X حرف گزینه درست است.\n\n%s\n\n%s")
MATH = "Solve the problem step by step. Finish with a final line of the form 'Answer: <number>'.\n\n%s"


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


def math_answer(text):
    t = synth.normalize(text)
    m = re.findall(r"answer\s*[:：]?\s*\$?\s*(-?[\d,]*\.?\d+)", t)
    nums = [m[-1].replace(",", "")] if m else re.findall(r"-?\d[\d,]*\.?\d*", t)[-1:]
    try:
        return float(nums[-1].replace(",", "")) if nums else None
    except ValueError:
        return None


def run(ctx):
    def one(case):
        name, row = case
        if name == "gsm8k":
            prompt = MATH % row["question"]
        else:
            opts = "\n".join("%s. %s" % ("ABCDEFGHIJ"[i], o) for i, o in enumerate(row["options"]))
            prompt = (MCQ_FA if name == "gmmlu_fa" else MCQ) % (row["question"], opts)
        try:
            r = ctx.client.chat([{"role": "user", "content": prompt}], max_tokens=ctx.max_tokens)
        except APIError as e:
            return {"set": name, "ok": False, "error": str(e)[:200]}
        if name == "gsm8k":
            got = math_answer(r["text"])
            ok = got is not None and abs(got - float(row["answer"])) < 1e-6
        else:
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


LABEL = {"mmlu_pro": "MMLU-Pro (knowledge + reasoning)", "gsm8k": "GSM8K (grade-school math)",
         "gmmlu_en": "Global-MMLU English", "gmmlu_fa": "Global-MMLU Persian (same questions)"}


def summarize(items, meta):
    rows, md = [], ["| set | accuracy (95% CI) | hit max_tokens | repetition loops |", "|---|---|---|---|"]
    acc = {}
    for name in SETS:
        g = [i for i in items if i["set"] == name]
        if not g:
            continue
        k = sum(1 for i in g if i["ok"])
        acc[name] = k / len(g)
        rows.append(("evals." + name, LABEL[name], synth.pct(k, len(g)), acc[name]))
        md.append("| %s | %s | %d | %d |" % (name, synth.pct(k, len(g)), sum(1 for i in g if i.get("cut")),
                                            sum(1 for i in g if i.get("degenerate"))))
    if "gmmlu_en" in acc and "gmmlu_fa" in acc:
        gap = acc["gmmlu_fa"] - acc["gmmlu_en"]
        rows.append(("evals.fa_gap", "Persian vs English gap (Global-MMLU)", "%+.1f points" % (100 * gap), gap))
    mp = [i for i in items if i["set"] == "mmlu_pro"]
    if mp:
        md += ["", "MMLU-Pro by category:", "", "| category | accuracy |", "|---|---|"]
        for c in sorted(set(i["cat"] for i in mp)):
            g = [i for i in mp if i["cat"] == c]
            md.append("| %s | %d/%d |" % (c, sum(1 for i in g if i["ok"]), len(g)))
    return rows, "\n".join(md)
