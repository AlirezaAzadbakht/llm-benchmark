"""Find one detail among thousands of near-identical records, across context lengths and depths."""
import random

from . import synth
from .client import APIError

LENGTHS = [1024, 4096, 8192, 16384, 32768, 65536, 131072]
DEPTHS = [0.0, 0.25, 0.5, 0.75, 1.0]
Q = {"en": ("What is the employee code of %s? Answer with just the code.",
            "What are the employee codes of %s? List each name with its code."),
     "fa": ("کد کارمندی %s چیست؟ فقط کد را بنویس.", "کدهای کارمندی %s چیست؟ هر نام را با کدش بنویس.")}


def build(cpt, lang, n_tokens, depths, seed):
    rng = random.Random(seed)
    needles, names = [], set()
    while len(needles) < len(depths):
        r = synth.record(rng, lang)
        if r["name"] not in names:
            names.add(r["name"])
            needles.append(r)
    hay = synth.haystack(rng, lang, max(200, int(n_tokens * cpt) - 300), avoid=names)
    for d, n in sorted(zip(depths, needles), key=lambda x: -x[0]):
        hay.insert(int(round(d * len(hay))), n)
    return "\n".join(r["text"] for r in hay), needles


def run(ctx):
    mx, gen = ctx.info.get("max_ctx"), ctx.max_tokens  # reasoning models think before answering: same budget as other suites
    lengths = [L for L in LENGTHS if not mx or L <= mx]
    if mx and (not lengths or mx > lengths[-1] * 1.2) and mx <= LENGTHS[-1] * 2:
        lengths.append(mx)  # also test right at the server's limit
    if ctx.quick:
        lengths = sorted(set([L for L in lengths if L in (4096, 16384)] + lengths[-1:]))
    depths = [0.0, 0.5, 1.0] if ctx.quick else DEPTHS
    cases = []
    for L in lengths:
        for d in depths:
            cases.append(("en-%d-d%d" % (L, d * 100), ("en", L, [d], "single")))
        cases.append(("en-%d-multi" % L, ("en", L, [0.2, 0.5, 0.8], "multi")))
    for L in [x for x in lengths if x in (4096, 16384, 32768)][: 1 if ctx.quick else 3]:
        cases.append(("fa-%d-d50" % L, ("fa", L, [0.5], "single")))

    def one(case):
        lang, L, ds, kind = case
        target = min(L, mx - gen - 256) if mx else L
        text, needles = build(ctx.info["cpt"][lang], lang, target, ds, "%s-%d-%s" % (lang, L, ds))
        sep = " و " if lang == "fa" else ", "
        q = Q[lang][0] % needles[0]["name"] if kind == "single" else Q[lang][1] % sep.join(n["name"] for n in needles)
        head = "فهرست زیر سوابق کارمندان است.\n\n" if lang == "fa" else "Below is a list of employee records.\n\n"
        base = {"len": L, "depth": ds[0], "lang": lang, "kind": kind}
        try:
            r = ctx.client.chat([{"role": "user", "content": head + text + "\n\n" + q}], max_tokens=gen)
        except APIError as e:
            return dict(base, score=0.0, rejected=True, error=str(e)[:300])
        found = sum(1 for n in needles if synth.has(r["text"], n["code"]))
        pt = r["usage"].get("prompt_tokens")
        return dict(base, score=found / len(needles), prompt_tokens=pt, truncated=bool(pt and pt < 0.8 * target),
                    cut=r["finish"] == "length", reply=r["text"][:300])
    ctx.map("longctx", cases, one, workers=min(8, ctx.args.workers))


def summarize(items, meta):
    single = [i for i in items if i["kind"] == "single" and i["lang"] == "en"]
    lengths = sorted(set(i["len"] for i in single))
    depths = sorted(set(i["depth"] for i in single))
    recall, eff = {}, 0
    for L in lengths:
        g = [i for i in single if i["len"] == L]
        recall[L] = sum(i["score"] for i in g) / len(g)
    for L in lengths:  # effective = longest length where it and every shorter one hold >= 90%
        if recall[L] < 0.9:
            break
        eff = L
    mx = meta.get("info", {}).get("max_ctx")
    miss = next((L for L in lengths if recall[L] < 0.9), None)
    val = "%dk of %s" % (eff // 1024, "%dk" % (mx // 1024) if mx else "?")
    cut = sum(1 for i in items if i.get("cut"))
    if miss or cut:
        val += " (%s)" % "; ".join(([("%dk: %.0f%% recall" % (miss // 1024, 100 * recall[miss]))] if miss else []) +
                                  (["%d replies hit max_tokens" % cut] if cut else []))
    rows = [("longctx.eff", "Effective context (needle recall ≥ 90%)", val, eff)]
    md = ["Needle grid (EN, one record among near-identical distractors; cell = found?):", "",
          "| length | " + " | ".join("%d%%" % (d * 100) for d in depths) + " | 3 needles | recall |",
          "|---|" + "---|" * (len(depths) + 2)]
    by = {i["id"]: i for i in items}
    for L in lengths:
        cells = []
        for d in depths:
            i = by.get("en-%d-d%d" % (L, d * 100))
            cells.append("—" if not i else "rejected" if i.get("rejected") else ("✔" if i["score"] == 1 else "✘") +
                         (" (trunc)" if i.get("truncated") else "") + (" (cut)" if i.get("cut") else ""))
        m = by.get("en-%d-multi" % L)
        cells.append("%d/3" % round(m["score"] * 3) if m and not m.get("rejected") else "—")
        md.append("| %dk | %s | %.0f%% |" % (L // 1024, " | ".join(cells), 100 * recall[L]))
    fa = [i for i in items if i["lang"] == "fa"]
    if fa:
        md.append("\nPersian needle: " + ", ".join("%dk %s" % (i["len"] // 1024, "✔" if i["score"] == 1 else "✘") for i in sorted(fa, key=lambda i: i["len"])))
    if any(i.get("truncated") for i in items):
        md.append("\n**Warning:** the server counted far fewer prompt tokens than sent: it is silently truncating "
                  "(Ollama: raise `num_ctx` / `OLLAMA_CONTEXT_LENGTH`).")
    if cut:
        md.append("\n**%d replies hit max_tokens** (marked \"cut\") before answering: the model spent the budget reasoning. "
                  "Raise `--max-tokens` or lower the reasoning effort." % cut)
    rej = [i for i in items if i.get("rejected")]
    if rej:
        md.append("\nRejected at %s: `%s`" % (sorted(set(i["len"] for i in rej)), rej[0]["error"][:200]))
    return rows, "\n".join(md)
