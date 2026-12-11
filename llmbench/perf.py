"""Speed and load: single-user TTFT / decode, prefill scaling, concurrency sweeps over three traffic shapes (max users at
an SLA), and a sustained overload: errors, mid-reply pauses, throughput drift, right answers under load, recovery."""
import random, time, uuid
from concurrent.futures import ThreadPoolExecutor

from . import longctx, synth
from .client import APIError

LEVELS = [1, 2, 4, 8, 16, 32, 64, 128, 256]
WORKLOADS = {"chat": "every request ~1k-token prompt",  # "chat" keeps the original conc-N ids
             "mixed": "70% chat 1k, 20% RAG 8k, 10% documents 32k",
             "shared": "one 4k system prompt shared by all, short unique question"}
SHARED = 4000  # tokens of the shared system prompt
_ignore_eos = [True]  # dropped after the first 400 that names it


def _records(seed, n_tokens, cpt):
    return "\n".join(r["text"] for r in synth.haystack(random.Random(seed), "en", int(n_tokens * cpt)))


def _msgs(ctx, n_tokens, shared=0):
    tag, cpt = uuid.uuid4().hex[:12], ctx.info["cpt"]["en"]  # unique prefix: no prefix-cache hits between requests
    msgs = [{"role": "user", "content": "[%s] Reference records:\n%s\n\nIgnore the records. Write a long, detailed story "
                                        "about a lighthouse keeper and a storm. Do not stop early." % (tag, _records(tag, n_tokens, cpt))}]
    if shared:  # identical in every request, so a prefix cache can skip its prefill
        msgs.insert(0, {"role": "system", "content": "Company reference records, the same for every user:\n" + _records("shared", shared, cpt)})
    return msgs


def _one(ctx, n_tokens, max_tokens, shared=0):
    msgs = _msgs(ctx, n_tokens, shared)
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


def _job(ctx, wl, rng, gen):
    """-> (prompt tokens, max output tokens, shared prefix tokens) for one request of workload wl."""
    if wl == "shared":
        return 200, gen, SHARED
    r = rng.random() if wl == "mixed" else 0
    n, out = (1000, gen) if r < .7 else (8000, gen) if r < .9 else (32000, 2 * gen)
    mx = ctx.info.get("max_ctx")
    return (max(256, min(n, int(0.9 * mx) - out)) if mx else n), out, 0  # 10%: token estimates are rough


def _q(xs, q):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def _stats(rs, wall):
    ok = [r for r in rs if "err" not in r]
    return {"n": len(rs), "errors": len(rs) - len(ok), "wall": wall,
            "ttft_avg": sum(r["ttft"] for r in ok) / len(ok) if ok else None,
            "ttft_p50": _q([r["ttft"] for r in ok], .5), "ttft_p95": _q([r["ttft"] for r in ok], .95),
            "tps_p50": _q([r["decode_tps"] for r in ok], .5), "stall_p95": _q([r.get("stall") for r in ok], .95),
            "agg_tps": sum(r["completion_tokens"] for r in ok) / wall if wall else None,
            "prompt_tokens": _q([r["prompt_tokens"] for r in ok], .5),
            "counted": ok[0]["counted"] if ok else None, "burst": sum(1 for r in ok if r.get("burst")), "sample_err": next((r["err"] for r in rs if "err" in r), None)}


def _sweep(ctx, wl, gen):
    """Closed loop: n users, each sends requests back to back, n = 1, 2, 4 … until the SLA fails twice in a row."""
    S, fails = "perf", 0
    for n in [x for x in LEVELS if x <= min(ctx.args.max_users, 64 if ctx.quick else 1 << 30)]:
        key = ("conc-%d" if wl == "chat" else wl + "-%d") % n
        s = ctx.store.get(S, key)
        if not s:
            ctx.log(S, "%s traffic: %d concurrent users" % (wl, n))
            rng = random.Random("%s-%d" % (wl, n))
            jobs = [_job(ctx, wl, rng, gen) for _ in range(n * (1 if ctx.quick else 2))]
            t = time.perf_counter()
            with ThreadPoolExecutor(n) as ex:
                rs = list(ex.map(lambda j: _one(ctx, *j), jobs))
            s = _stats(rs, time.perf_counter() - t)
            s.update(workload=wl, users=n, sla_ttft=ctx.args.sla_ttft, sla_tps=ctx.args.sla_tps,
                     sla_ok=bool(s["errors"] <= 0.05 * s["n"] and s["ttft_p95"] is not None and s["ttft_p95"] <= ctx.args.sla_ttft
                                 and (s["tps_p50"] or 0) >= ctx.args.sla_tps))
            ctx.store.add(S, key, s)
        fails = 0 if s["sla_ok"] else fails + 1
        if fails >= 2 or s["errors"] > 0.05 * s["n"]:
            break


def _probes(ctx):
    """Needle lookups in 4k tokens with a known answer (code): are answers still right when the server is overloaded?"""
    out = []
    for k in range(8):
        text, nd = longctx.build(ctx.info["cpt"]["en"], "en", 4000, [0.5], "probe-%d" % k)
        q = "Below is a list of employee records.\n\n%s\n\n%s" % (text, longctx.Q["en"][0] % nd[0]["name"])
        out.append(([{"role": "user", "content": q}], nd[0]["code"]))
    return out


def _ask(ctx, probe):
    try:
        return synth.has(ctx.perf_client.stream_chat(probe[0], max_tokens=min(ctx.max_tokens, 4096))["text"], probe[1])
    except Exception:
        return False


def _overload(ctx, gen):
    """2x the users the plain sweep served within SLA, mixed traffic, back to back for a few minutes."""
    S, q = "perf", ctx.quick
    cap = max([n for n in LEVELS if (ctx.store.get(S, "conc-%d" % n) or {}).get("sla_ok")] or [1])
    users, secs = min(ctx.args.max_users, 64 if q else 1 << 30, max(4, 2 * cap)), 20 if q else 180
    probes = _probes(ctx)
    ctx.log(S, "answer probes, server idle")
    alone = [_ask(ctx, p) for p in probes[:4 if q else 8]]
    ctx.log(S, "overload: %d users, mixed traffic, %d s" % (users, secs))
    load, under, t0 = [], [], time.perf_counter()

    def user(u):
        rng, i = random.Random("overload-%d" % u), 0
        while time.perf_counter() - t0 < secs:
            if i % 4 == 1:  # every 4th request is a probe; early, so slow servers still get some
                under.append(_ask(ctx, probes[(u + i) % len(probes)]))
            else:
                r = _one(ctx, *_job(ctx, "mixed", rng, gen))
                r["end"] = time.perf_counter() - t0
                load.append(r)
            i += 1
    with ThreadPoolExecutor(users) as ex:
        list(ex.map(user, range(users)))
    s = _stats(load, time.perf_counter() - t0)

    def tps(a, b):  # output tokens of requests finishing in [a, b) s, per second
        return sum(r["completion_tokens"] for r in load if "err" not in r and a <= r["end"] < b) / (b - a)
    after = _one(ctx, 1000, 16)
    s.update(users=users, secs=secs, tps_mid=tps(secs / 3, 2 * secs / 3), tps_last=tps(2 * secs / 3, secs),
             alone=[sum(alone), len(alone)], under=[sum(under), len(under)],
             after_ok="err" not in after, after_ttft=after.get("ttft"), after_err=after.get("err"))
    ctx.store.add(S, "overload", s)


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

    for wl in WORKLOADS:
        _sweep(ctx, wl, gen)
    if not st.get(S, "overload"):
        _overload(ctx, gen)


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
    for wl, desc in WORKLOADS.items():
        conc = sorted((i for i in items if "sla_ok" in i and i.get("workload", "chat") == wl), key=lambda i: i["users"])
        if not conc:
            continue
        sla = "p95 TTFT ≤ %ss, ≥ %s tok/s each" % (conc[0]["sla_ttft"], conc[0]["sla_tps"])
        okn = [i["users"] for i in conc if i["sla_ok"]]
        best = max(okn or [0])
        users = "0 (fails at 1 user)" if not okn else str(best) + ("+ (highest level tested)" if best == conc[-1]["users"] else "")
        if wl == "chat":
            peak = max(conc, key=lambda i: i["agg_tps"] or 0)
            rows += [("perf.users", "Max concurrent users (%s)" % sla, users, best),
                     ("perf.peak", "Peak throughput", "%s tok/s @ %d users" % (_f(peak["agg_tps"], "%.0f"), peak["users"]), peak["agg_tps"])]
        else:
            rows.append(("perf.users_" + wl, "Max concurrent users, %s traffic (%s)" % (wl, desc), users, best))
        if wl == "mixed":  # long prompts arriving freeze replies already streaming, unless the server chunks its prefill
            at = next((i for i in conc if i["users"] == best), conc[0])
            rows.append(("perf.stall", "Longest pause mid-reply, p95 (mixed traffic, %d users)" % at["users"],
                         _f(at.get("stall_p95"), "%.2f s"), at.get("stall_p95")))
        md += ["Concurrency sweep, %s traffic (%s; SLA: %s):" % (wl, desc, sla), "",
               "| users | TTFT p50 | TTFT p95 | tok/s per user (p50) | pause mid-reply p95 | total tok/s | errors | SLA |",
               "|---|---|---|---|---|---|---|---|"]
        md += ["| %d | %s | %s | %s | %s | %s | %d/%d | %s |" % (
            i["users"], _f(i["ttft_p50"]), _f(i["ttft_p95"]), _f(i["tps_p50"], "%.1f"), _f(i.get("stall_p95")),
            _f(i["agg_tps"], "%.0f"), i["errors"], i["n"], "ok" if i["sla_ok"] else "FAIL") for i in conc]
        errs = [i["sample_err"] for i in conc if i.get("sample_err")]
        md += ["\nSample error: `%s`" % errs[-1]] if errs else []
        md.append("")
    o = by.get("overload")
    if o:
        drift = 100 * (o["tps_last"] / o["tps_mid"] - 1) if o["tps_mid"] else None
        rows += [("perf.overload", "Overload: %d users (2× capacity), mixed traffic, %d s" % (o["users"], o["secs"]),
                  "%.0f%% errors, p95 TTFT %s s, pause p95 %s s, throughput last vs middle third %s" % (
                      100 * o["errors"] / max(1, o["n"]), _f(o["ttft_p95"], "%.1f"), _f(o["stall_p95"], "%.1f"),
                      _f(drift, "%+.0f%%")), o["errors"] / max(1, o["n"])),
                 ("perf.load_answers", "Right answers under overload (server idle)", "%d/%d (%d/%d)" % tuple(o["under"] + o["alone"]),
                  o["under"][0] / max(1, o["under"][1])),
                 ("perf.recovery", "Serves a new user right after overload", "yes, TTFT %s s" % _f(o["after_ttft"]) if o["after_ok"]
                  else "NO: %s" % (o["after_err"] or "")[:80], 1 if o["after_ok"] else 0)]
        md += ["Overload: %d users sent mixed traffic back to back for %d s (%d requests, %d errors, %s output tok/s overall). "
               "Every 4th request was a 4k needle lookup with a known answer: %d/%d right under load, %d/%d with the server idle. "
               "Throughput by thirds is counted by when requests finished: middle %s tok/s, last %s tok/s; a drop means the server "
               "degrades under sustained pressure (KV cache preemption, memory)." % (
                   o["users"], o["secs"], o["n"], o["errors"], _f(o["agg_tps"], "%.0f"), o["under"][0], o["under"][1],
                   o["alone"][0], o["alone"][1], _f(o["tps_mid"], "%.0f"), _f(o["tps_last"], "%.0f"))]
        md += ["\nSample error: `%s`" % o["sample_err"]] if o.get("sample_err") else []
    return rows, "\n".join(md)
