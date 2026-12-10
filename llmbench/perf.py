"""Speed: single-user TTFT / decode, prefill scaling, concurrency sweep -> max users at an SLA."""
import random, time, uuid
from concurrent.futures import ThreadPoolExecutor

from . import synth
from .client import APIError

LEVELS = [1, 2, 4, 8, 16, 32, 64, 128, 256]
_ignore_eos = [True]  # dropped after the first 400 that names it


def _msgs(ctx, n_tokens):
    tag = uuid.uuid4().hex[:12]  # unique prefix: no prefix-cache hits between requests
    filler = "\n".join(r["text"] for r in synth.haystack(random.Random(tag), "en", int(n_tokens * ctx.info["cpt"]["en"])))
    return [{"role": "user", "content": "[%s] Reference records:\n%s\n\nIgnore the records. Write a long, detailed story "
                                        "about a lighthouse keeper and a storm. Do not stop early." % (tag, filler)}]


def _one(ctx, n_tokens, max_tokens):
    msgs = _msgs(ctx, n_tokens)
    while True:
        kw = {"max_tokens": max_tokens}
        if _ignore_eos[0]:
            kw["ignore_eos"] = True
        try:
            return ctx.perf_client.stream_chat(msgs, **kw)
        except APIError as e:
            if _ignore_eos[0] and e.status == 400 and "ignore_eos" in e.body:
                _ignore_eos[0] = False
                continue
            return {"err": str(e)[:300]}
        except Exception as e:
            return {"err": str(e)[:300]}


def _q(xs, q):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def _stats(rs, wall):
    ok = [r for r in rs if "err" not in r]
    return {"n": len(rs), "errors": len(rs) - len(ok), "wall": wall,
            "ttft_avg": sum(r["ttft"] for r in ok) / len(ok) if ok else None,
            "ttft_p50": _q([r["ttft"] for r in ok], .5), "ttft_p95": _q([r["ttft"] for r in ok], .95),
            "tps_p50": _q([r["decode_tps"] for r in ok], .5),
            "agg_tps": sum(r["completion_tokens"] for r in ok) / wall if wall else None,
            "prompt_tokens": _q([r["prompt_tokens"] for r in ok], .5),
            "counted": ok[0]["counted"] if ok else None, "burst": sum(1 for r in ok if r.get("burst")), "sample_err": next((r["err"] for r in rs if "err" in r), None)}


def run(ctx):
    S, st, q = "perf", ctx.store, ctx.quick
    gen = 128 if q else 256
    if not st.get(S, "single"):
        ctx.log(S, "single user")
        t = time.perf_counter()
        rs = [_one(ctx, 1000, gen) for _ in range(3 if q else 5)]
        st.add(S, "single", _stats(rs, time.perf_counter() - t))

    mx = ctx.info.get("max_ctx")
    for L in [1024, 4096, 16384, 32768]:
        if st.get(S, "prefill-%d" % L) or mx and L + 64 > mx:
            continue
        ctx.log(S, "prefill %d tokens" % L)
        rs = [_one(ctx, L, 8) for _ in range(2)]
        s = _stats(rs, 1)
        ok = [r for r in rs if "err" not in r and r.get("prompt_tokens")]
        s["prefill_tps"] = sum(r["prompt_tokens"] / r["ttft"] for r in ok) / len(ok) if ok else None
        st.add(S, "prefill-%d" % L, s)

    fails = 0
    for n in [x for x in LEVELS if x <= min(ctx.args.max_users, 64 if q else 1 << 30)]:
        s = st.get(S, "conc-%d" % n)
        if not s:
            ctx.log(S, "%d concurrent users" % n)
            t = time.perf_counter()
            with ThreadPoolExecutor(n) as ex:
                rs = list(ex.map(lambda _: _one(ctx, 1000, gen), range(n * (1 if q else 2))))
            s = _stats(rs, time.perf_counter() - t)
            s.update(users=n, sla_ttft=ctx.args.sla_ttft, sla_tps=ctx.args.sla_tps,
                     sla_ok=bool(s["errors"] <= 0.05 * s["n"] and s["ttft_p95"] is not None and s["ttft_p95"] <= ctx.args.sla_ttft
                                 and (s["tps_p50"] or 0) >= ctx.args.sla_tps))
            st.add(S, "conc-%d" % n, s)
        fails = 0 if s["sla_ok"] else fails + 1
        if fails >= 2 or s["errors"] > 0.05 * s["n"]:
            break


def _f(x, fmt="%.2f"):
    return fmt % x if x is not None else "n/a"


def summarize(items, meta):
    by = {i["id"]: i for i in items}
    rows, md = [], []
    s = by.get("single")
    if s:
        rows += [("perf.ttft", "Avg time to first token (1 user, ~1k prompt)", _f(s["ttft_avg"], "%.3f s"), s["ttft_avg"]),
                 ("perf.tps", "Decode speed (1 user)", _f(s["tps_p50"], "%.1f tok/s"), s["tps_p50"])]
        md.append("Single user: TTFT avg %s s, p95 %s s, decode %s tok/s (token count from %s, %d errors).\n" % (
            _f(s["ttft_avg"], "%.3f"), _f(s["ttft_p95"], "%.3f"), _f(s["tps_p50"], "%.1f"), s["counted"], s["errors"]))
        if s.get("burst"):
            rows[-1] = rows[-1][:2] + (_f(s["tps_p50"], "%.1f tok/s") + " (reply arrives in one burst)", s["tps_p50"])
            md.append("**The server buffers replies and sends them in one burst** (typical of API gateways), so true decode "
                      "speed can't be timed; tok/s here is tokens / whole request time.\n")
    pre = sorted((i for i in items if i["id"].startswith("prefill-")), key=lambda i: int(i["id"][8:]))
    if pre:
        md += ["| prompt tokens | TTFT avg | prefill tok/s | errors |", "|---|---|---|---|"]
        md += ["| %s | %s s | %s | %d |" % (i["prompt_tokens"] or i["id"][8:], _f(i["ttft_avg"], "%.3f"),
                                           _f(i.get("prefill_tps"), "%.0f"), i["errors"]) for i in pre]
        big = [i for i in pre if i.get("prefill_tps")]
        if big:
            b = big[-1]
            rows.append(("perf.prefill", "Prefill speed (%s-token prompt)" % b["prompt_tokens"],
                         "%s tok/s, TTFT %s s" % (_f(b["prefill_tps"], "%.0f"), _f(b["ttft_avg"])), b["prefill_tps"]))
        md.append("")
    conc = sorted((i for i in items if i["id"].startswith("conc-")), key=lambda i: i["users"])
    if conc:
        sla = "p95 TTFT ≤ %ss, ≥ %s tok/s each" % (conc[0]["sla_ttft"], conc[0]["sla_tps"])
        okn = [i["users"] for i in conc if i["sla_ok"]]
        peak = max(conc, key=lambda i: i["agg_tps"] or 0)
        users = "0 (fails at 1 user)" if not okn else str(max(okn)) + ("+ (highest level tested)" if max(okn) == conc[-1]["users"] else "")
        rows += [("perf.users", "Max concurrent users (%s)" % sla, users, max(okn or [0])),
                 ("perf.peak", "Peak throughput", "%s tok/s @ %d users" % (_f(peak["agg_tps"], "%.0f"), peak["users"]), peak["agg_tps"])]
        md += ["Concurrency sweep (SLA: %s):" % sla, "",
               "| users | TTFT p50 | TTFT p95 | tok/s per user (p50) | total tok/s | errors | SLA |", "|---|---|---|---|---|---|---|"]
        md += ["| %d | %s | %s | %s | %s | %d/%d | %s |" % (i["users"], _f(i["ttft_p50"]), _f(i["ttft_p95"]), _f(i["tps_p50"], "%.1f"),
                                                          _f(i["agg_tps"], "%.0f"), i["errors"], i["n"], "ok" if i["sla_ok"] else "FAIL")
               for i in conc]
        errs = [i["sample_err"] for i in conc if i.get("sample_err")]
        if errs:
            md.append("\nSample error: `%s`" % errs[-1])
    return rows, "\n".join(md)
