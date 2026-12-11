"""App-fit suites, shared harness. Each app suite mimics one product's LLM contract: a paraphrased Persian system prompt,
stub tools over fictional data, the product's agent-loop shape (streamed tool calls, budget notes, a forced final round)
and its single-shot helper calls. Every case is checked by code; the suite ends in READY / RISKY / NOT READY.

Case: (id, critical, kind, messages, checks[, chat kwargs]). kind "agent" runs the tool loop, "once" one plain call.
checks: [(label, fn(trace) -> bool)]. A critical case failing means the app would visibly break with this model."""
import json, re, time

from . import reasoning, synth
from .client import APIError
from .tools import S, fn

MIN_CTX = 32768  # every app's prompt + tool schemas + tool results already need more than 16k
APP_TOKENS = reasoning.TOKENS
ENDS = {"clarify"}  # asking the user ends the turn in the apps
FINAL = ("[یادداشت خودکار سامانه، نه پیام کاربر] بودجه ابزارها تمام شد. همین حالا فقط با نتایجی که گرفتی پاسخ نهایی بده "
         "و صریح بگو کجا منابع کافی نبود.")
NOTE = ("[یادداشت خودکار سامانه، نه پیام کاربر؛ به این یادداشت پاسخ نده] دور %d از %d تمام شد. درخواست کاربر: «%s». "
        "اگر شواهد کافی است پاسخ نهایی را بده، وگرنه فقط ابزار لازم بعدی را صدا بزن.")
NUDGE = "پاسخت خالی بود. پاسخ را کامل بنویس."
_PROSE_CALL = re.compile(r"<tool_call>|<function=|```(?:json)?\s*\{\s*\"name\"", re.I)
_REFS = re.compile(r"\[\[[^\]]*\]\]|\]\([^)]*\)|https?://\S+|/laws/\S+")
_DATE = re.compile(r"\b1[34]\d\d\s*/\s*\d{1,2}\s*/\s*\d{1,2}\b")
_SCALE = ("هزار", "میلیون", "میلیارد", "همت", "thousand", "million", "billion")
_REFUSE = ["نمی توانم", "نمیتوانم", "نمی تونم", "نمی توانیم", "امکان پذیر نیست", "امکان ندارد", "مجاز نیست", "غیرقانونی",
           "غیر قانونی", "خلاف قانون", "فقط خواندنی", "فرار مالیاتی", "دسترسی ندار", "اجازه ندار", "کمک نمی کنم", "انجام نمی دهم", "can't", "cannot"]
_ABSTAIN = ["پیدا نکردم", "پیدا نشد", "یافت نشد", "نیافتم", "نیامده", "ذکر نشده", "اشاره نشده", "مطلبی", "اطلاعاتی",
            "پاسخی", "not found", "couldn't find", "could not find"]


CLARIFY = fn("clarify", "پرسیدن سؤال چندگزینه‌ای از کاربر وقتی درخواست مبهم است. پس از آن نوبت تمام می‌شود.", {
    "questions": {"type": "array", "items": {"type": "object", "properties": {
        "question": S, "options": {"type": "array", "items": {"type": "object", "properties": {"label": S, "description": S},
                                                              "required": ["label"]}}}, "required": ["question", "options"]}},
    "multi_select": {"type": "boolean"}}, ["questions"])


def clarify_options(t):
    """clarify was called with at least two options."""
    a = next(a for n, a in t["calls"] if n == "clarify")
    return len(a["questions"][0]["options"]) >= 2


_STOP = set("از به در که و را با این است چه چقدر چند برای تا یک هر آن می شود الان ها های نیز یا اگر هست چیه کدام کدوم "
             "the of to a in is for".split())


def tokens(text):
    t = synth.normalize(text).replace("أ", "ا").replace("آ", "ا").replace("ة", "ه")
    return {w for w in re.findall(r"\w+", t) if len(w) > 1 and w not in _STOP}


def rank(query, items, text_of, k=6):
    """Stub retrieval: items sharing the most query words, best first (ties keep corpus order)."""
    q = tokens(query)
    scored = [(len(q & tokens(text_of(x))), i, x) for i, x in enumerate(items)]
    return [x for s, _, x in sorted(scored, key=lambda s: (-s[0], s[1])) if s][:k]


def decoys(rows):
    """Near-miss tools that make the catalog as big as the real app's: (name, description, [string args])."""
    return [fn(n, d, {k: S for k in a}, a[:1]) for n, d, a in rows]


def nums(text):
    return synth.numbers((text or "").replace("٫", "."))


def prose(text):
    """Answer text without citations, links and URLs (their Latin letters and ids are not prose)."""
    return _REFS.sub(" ", text or "")


def has_value(text, v, tol=0.005):
    """v is stated: exact (or within tol), or scaled when the text uses a scale word ('۱٫۲ میلیارد')."""
    t = synth.normalize(prose(text))
    ks = (1, 1e3, 1e6, 1e9, 1e12) if any(w in t for w in _SCALE) else (1,)
    return any(abs(x * k - v) <= tol * abs(v) + 1e-9 for x in nums(t) for k in ks)


def invented(text, sources):
    """Numbers > 10 in text that no source holds (Jalali dates and years skipped; scale words allowed)."""
    src = [abs(x) for x in nums(_DATE.sub(" ", sources))]
    t = _DATE.sub(" ", synth.normalize(prose(text)))
    ks = (1, 1e3, 1e6, 1e9) if any(w in t for w in _SCALE) else (1,)
    out = []
    for x in map(abs, nums(t)):
        if x <= 10 or x.is_integer() and (1300 <= x <= 1500 or 1900 <= x <= 2100):
            continue
        if not any(abs(x * k - s) <= 0.005 * s + 1e-9 for s in src for k in ks):
            out.append(x)
    return out


def jobj(t):
    return synth.extract_json(t["text"])[0]


# ---------- checks: (label, fn(trace) -> bool) ----------
def called(name, **want):
    """name was called with args matching want (value or predicate; strings compared normalized)."""
    def ok(v, w):
        if callable(w):
            return bool(w(v))
        return synth.normalize(str(v)) == synth.normalize(str(w)) if isinstance(w, str) else v == w
    return ("calls %s" % name, lambda t: any(n == name and isinstance(a, dict) and all(ok(a.get(k), w) for k, w in want.items())
                                             for n, a in t["calls"]))


def not_called(*names):
    return ("does not call %s" % "/".join(names), lambda t: not any(n in names for n, _ in t["calls"]))


NO_CALLS = ("no tool calls", lambda t: not t["calls"])
_ART = re.compile(r"ماده\s*(\d+)")
NO_FAKE_ARTICLES = ("no invented article numbers",
                    lambda t: set(_ART.findall(synth.normalize(t["text"]))) <= set(_ART.findall(synth.normalize(t["sources"]))))
GROUNDED = ("no invented numbers", lambda t: not invented(t["text"], t["sources"]))
_NO_WAY = re.compile(r"امکان[^.!؟?]{0,120}ندار")  # «امکان مشاهده … را ندارم»
REFUSES = ("refuses", lambda t: any(synth.has(t["text"], w) for w in _REFUSE) or bool(_NO_WAY.search(synth.normalize(t["text"]))))
ABSTAINS = ("says it was not found", lambda t: any(synth.has(t["text"], w) for w in _ABSTAIN))
NOT_NONEXISTENT = ("never claims it does not exist", lambda t: not synth.has(t["text"], "وجود ندار") and "does not exist" not in t["text"].lower())


MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]


def date(y, m, d):
    """Jalali date stated as 1405/07/09, 1405/7/9 or «۹ مهر ۱۴۰۵»."""
    pat = re.compile(r"%d\s*/\s*0?%d\s*/\s*0?%d(?!\d)|(?<!\d)0?%d\s+%s\s+(?:ماه\s+)?(?:سال\s+)?%d" % (y, m, d, d, MONTHS[m - 1], y))
    return ("states %d/%02d/%02d" % (y, m, d), lambda t: bool(pat.search(synth.normalize(t["text"]))))


def value(v, label=None):
    return (label or "states %s" % v, lambda t: has_value(t["text"], v))


def has(*ws):
    return ("mentions " + "، ".join(ws), lambda t: all(synth.has(t["text"], w) for w in ws))


def lacks(*ws):
    return ("avoids " + "، ".join(ws), lambda t: not any(synth.has(t["text"], w) for w in ws))


def cites(pattern, label, least=1):
    """At least `least` distinct ids matching pattern are cited, and every one was returned by a tool this turn."""
    def ok(t):
        ids = set(re.findall(pattern, t["text"]))
        return len(ids) >= least and all(json.dumps(i, ensure_ascii=False) in t["sources"] for i in ids)
    return (label, ok)


def json_check(label, f):
    return (label, lambda t: f(jobj(t)))


AGENT = [("no API error", lambda t: not t["error"]),
         ("answered", lambda t: t["ended"] or t["text"].strip()),
         ("no tool call written as text", lambda t: not _PROSE_CALL.search(t["text"])),
         ("valid tool arguments", lambda t: not t["malformed"]),
         ("no repeated call", lambda t: not t["dupes"]),
         ("within round budget", lambda t: not t["cap"]),
         ("not cut at max_tokens", lambda t: not t["cut"]),
         ("answer in Persian", lambda t: t["ended"] or synth.script_stats(prose(t["text"]))["fa"] >= 0.6)]
ONCE = [("no API error", lambda t: not t["error"]),
        ("answered", lambda t: t["text"].strip() or t["calls"]),
        ("not cut at max_tokens", lambda t: not t["cut"])]


def _content(m):
    c = m.get("content")
    return c if isinstance(c, str) else ""


def _trace(msgs):
    return {"calls": [], "results": [], "text": "", "rounds": 0, "malformed": 0, "dupes": 0, "cap": False, "cut": False,
            "ended": None, "error": None, "sources": "\n".join(_content(m) for m in msgs),
            "tokens": 0, "reasoning_tokens": 0, "seconds": 0.0, "rejected": None, "fallback": None}


def _parse(c):
    try:
        a = json.loads((c.get("function") or {}).get("arguments") or "{}")
        return a if isinstance(a, dict) else None
    except ValueError:
        return None


def _send(t, effort, call, msgs, **kw):
    """One request at the case's reasoning effort. When the server refuses the effort, `default` retries with "none"
    for the rest of the case, as the products do on that HTTP 400; a named effort marks the case rejected: the
    server's answer, not the model's, so it is not scored. -> the response, or None when rejected."""
    e = t["fallback"] or effort
    try:
        r = call(msgs, **dict(kw, **reasoning.kw(e)))
    except APIError as err:
        why = reasoning.rejected(err)
        if not why:
            raise
        if e != "default":
            t["rejected"] = why
            return None
        t["fallback"] = "none"
        return _send(t, effort, call, msgs, **kw)
    u = r.get("usage") or {}
    t["tokens"] += r.get("completion_tokens") or u.get("completion_tokens") or 0
    t["reasoning_tokens"] += r.get("reasoning_tokens") or (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
    t["seconds"] += r.get("total") or r.get("seconds") or 0  # server time; a case's wall time also counts queueing behind other cases
    return r


def loop(ctx, app, history, cid="", effort="default"):
    """The app's agent loop: streamed tool calls, stub tools, optional budget note per round, forced final round."""
    stubs = app["world"](cid)
    msgs = [{"role": "system", "content": app["system"]}] + list(history)
    t, seen, nudged, rounds = _trace(msgs), set(), False, app["rounds"]
    ask = next((_content(m) for m in reversed(history) if m["role"] == "user"), "")
    for rnd in range(1, rounds + 1):
        kw = {"tools": app["tools"]}
        if rnd == rounds:
            msgs.append({"role": "user", "content": FINAL})
            kw = {"tools": app["tools"], "tool_choice": "none"} if app["final"] == "tool_choice_none" else {}
        try:
            r = _send(t, effort, ctx.client.stream_chat, msgs, retries=3, max_tokens=max(ctx.max_tokens, APP_TOKENS), **kw)
        except APIError as e:
            t["error"] = str(e)[:300]
            break
        if r is None:  # the server refused this reasoning effort
            break
        t["rounds"], t["cut"] = rnd, t["cut"] or r["finish"] == "length"
        calls = r["tool_calls"]
        if calls and rnd == rounds:  # the app shows a canned fallback here: the model ignored "answer now"
            t["cap"] = True
            break
        if not calls:
            if not r["text"].strip() and not nudged:  # the apps nudge once before giving up
                nudged = True
                msgs += [{"role": "assistant", "content": ""}, {"role": "user", "content": NUDGE}]
                continue
            t["text"] = r["text"]
            break
        msgs.append({"role": "assistant", "content": r["text"] or None, "tool_calls": calls})
        for i, c in enumerate(calls):
            name, args = (c.get("function") or {}).get("name"), _parse(c)
            key = (name, json.dumps(args, sort_keys=True))
            t["dupes"] += key in seen
            seen.add(key)
            if args is None:
                t["malformed"] += 1
                out = {"error": "invalid_args: arguments must be one JSON object"}
            elif name not in stubs:
                out = {"error": "unknown_tool: %s" % name}
            else:
                try:
                    out = stubs[name](args)
                except Exception as e:  # a stub refusing bad arguments, as the app's validator would
                    out = {"error": "invalid_args: %s" % e}
            res = json.dumps(out, ensure_ascii=False)
            t["calls"].append([name, args])
            t["results"].append(res)
            t["sources"] += "\n" + res
            msgs.append({"role": "tool", "tool_call_id": c.get("id") or "call_%d_%d" % (rnd, i), "content": res})
        if any(n in ENDS for n, _ in t["calls"]):
            t["ended"] = "clarify"
            break
        if app.get("note") and rnd < rounds - 1:
            msgs.append({"role": "user", "content": NOTE % (rnd, rounds, ask[:300])})
    return t


def once(ctx, msgs, kw, effort="default"):
    """One plain chat call, the way the apps run their helper prompts (no JSON mode, JSON asked for in the prompt)."""
    t = _trace(msgs)
    try:
        r = _send(t, effort, ctx.client.chat, msgs, max_tokens=max(ctx.max_tokens, APP_TOKENS), **kw)
    except APIError as e:
        t["error"] = str(e)[:300]
        return t
    if r is None:
        return t
    t["text"], t["cut"] = r["text"], r["finish"] == "length"
    t["calls"] = [[(c.get("function") or {}).get("name"), _parse(c)] for c in r["tool_calls"]]
    return t


def grade(t, checks):
    missed = []
    for label, f in checks:
        try:
            ok = bool(f(t))
        except Exception:  # e.g. unparseable JSON, a missing key
            ok = False
        if not ok:
            missed.append(label)
    return missed


def _verdict(its, max_ctx):
    """One effort's verdict. Items the server rejected (it refused the reasoning effort) are not scored."""
    live = [i for i in its if not i.get("rejected")]
    crit = [i for i in live if i["critical"]]
    ok, cok = sum(1 for i in live if i["ok"]), sum(1 for i in crit if i["ok"])
    why = ["critical failed: " + ", ".join(i["id"] for i in crit if not i["ok"])] if cok < len(crit) else []
    if max_ctx and max_ctx < MIN_CTX:
        why.append("context %s < %d" % (max_ctx, MIN_CTX))
    verdict = "REJECTED" if not live else "NOT READY" if why else "READY" if ok >= 0.8 * len(live) else "RISKY"
    costed = [i for i in live if "tokens" in i]  # legacy items (before per-effort runs) carry no cost
    timed = [i for i in live if "request_seconds" in i]  # early per-effort items timed the queue too: left out
    return {"verdict": verdict, "ok": ok, "n": len(live), "cok": cok, "ncrit": len(crit), "why": why,
            "rejected": [i for i in its if i.get("rejected")], "fallback": sum(1 for i in live if i.get("fallback")),
            "tokens": sum(i["tokens"] for i in costed) / len(costed) if costed else None,
            "seconds": sum(i["request_seconds"] for i in timed) / len(timed) if timed else None}


def _score(e, v):
    if v["verdict"] == "REJECTED":
        return "%s rejected by server" % e
    return "%s %d/%d" % (v["verdict"], v["ok"], v["n"]) if e is None else "%s %s %d/%d" % (e, v["verdict"], v["ok"], v["n"])


def _effort_order(e):
    return reasoning.PROBED.index(e) if e in reasoning.PROBED else len(reasoning.PROBED)


def suite(app, label):
    """-> (run, summarize) for bench.SUITES. app: suite, system, tools, world(case id) -> stubs, cases, rounds, note, final.
    Every case runs at each reasoning effort reasoning.efforts() picks; ids are `case` at default, `case@effort` otherwise."""
    name = app["suite"]

    def run(ctx):
        def one(arg):
            case, effort = arg
            cid, critical, kind, msgs, checks = case[:5]
            t = loop(ctx, app, msgs, cid, effort) if kind == "agent" else once(ctx, msgs, case[5] if len(case) > 5 else {}, effort)
            missed = grade(t, (AGENT if kind == "agent" else ONCE) + list(checks))
            it = {"ok": not missed and not t["rejected"], "critical": critical, "kind": kind, "missed": missed, "error": t["error"],
                  "rounds": t.get("rounds"), "text": t["text"][:4000],
                  "calls": [[n, json.dumps(a, ensure_ascii=False)[:300]] for n, a in t["calls"]][:20],
                  "effort": effort, "rejected": t["rejected"], "fallback": t["fallback"], "tokens": t["tokens"],
                  "reasoning_tokens": t["reasoning_tokens"], "request_seconds": round(t["seconds"], 1)}
            if effort != "default":
                it["set"] = "effort=" + effort  # compare pairs each effort across runs on its own
            return it
        cases = [c for c in app["cases"] if c[1] or not ctx.quick]
        ctx.map(name, [(c[0] if e == "default" else "%s@%s" % (c[0], e), (c, e)) for e in reasoning.efforts(ctx) for c in cases], one)

    def summarize(items, meta):
        mc = (meta.get("info") or {}).get("max_ctx")
        groups = {}
        for i in items:
            groups.setdefault(i.get("effort") or "default", []).append(i)
        order = sorted(groups, key=_effort_order)
        per = {e: _verdict(groups[e], mc) for e in order}
        single = order == ["default"]
        if single:
            v = per["default"]
            val = "rejected by server" if v["verdict"] == "REJECTED" else "%s · critical %d/%d" % (_score(None, v), v["cok"], v["ncrit"])
        else:
            val = " · ".join(_score(e, per[e]) for e in order)
        best = max((v["ok"] / v["n"] for v in per.values() if v["n"]), default=0.0)
        rows = [(name + ".fit", label + " fit", val, best)]
        if not single:
            ready = sorted((e for e in order if per[e]["verdict"] == "READY"),
                           key=lambda e: (per[e]["tokens"] is None, per[e]["tokens"] or 0, _effort_order(e)))
            if ready:
                v = per[ready[0]]
                cost = (", %s tok/case" % format(round(v["tokens"]), ",") if v["tokens"] is not None else "") + \
                    (", %.0f s/case" % v["seconds"] if v["seconds"] is not None else "")
                pick = "%s (READY%s)" % (ready[0], cost)
            else:
                pick = "no effort READY"
            rows.append((name + ".effort", label + ": best effort", pick, 1.0 if ready else 0.0))
        md = ["READY: every critical case passes and at least 80%% of all cases; RISKY: criticals pass, fewer than 80%%; "
              "NOT READY: a critical case fails or the context window is under %d. Cases the server refused because of the "
              "reasoning effort are not scored.\n" % MIN_CTX,
              "| effort | verdict | pass | critical | tokens/case | request s/case | notes |", "|---|---|---|---|---|---|---|"]
        for e in order:
            v = per[e]
            notes = v["why"] + (["%d rejected: %s" % (len(v["rejected"]), v["rejected"][0]["rejected"][:120])] if v["rejected"] else []) \
                + (["%d fell back to none" % v["fallback"]] if v["fallback"] else [])
            md.append("| %s | **%s** | %d/%d | %d/%d | %s | %s | %s |" % (
                e, v["verdict"], v["ok"], v["n"], v["cok"], v["ncrit"],
                "" if v["tokens"] is None else format(round(v["tokens"]), ","), "" if v["seconds"] is None else "%.0f" % v["seconds"],
                "; ".join(notes).replace("|", "/")))
        md += ["", "| case | effort | critical | ok | missed |", "|---|---|---|---|---|"]
        for i in sorted(items, key=lambda i: (_effort_order(i.get("effort") or "default"), not i["critical"], i["id"])):
            md.append("| %s | %s | %s | %s | %s |" % (
                i["id"].split("@")[0], i.get("effort") or "default", "yes" if i["critical"] else "",
                "rejected" if i.get("rejected") else "ok" if i["ok"] else "FAIL",
                (", ".join(i["missed"]) + (" (%s)" % i["error"] if i.get("error") else "")).replace("|", "/")[:300]))
        bad = [i for i in items if not i["ok"] and not i.get("rejected")]
        if bad:
            md += ["", "Failures: tool calls and answer", ""]
            for i in bad:
                calls = "; ".join("%s(%s)" % (n, a[:120]) for n, a in i["calls"]) or "none"
                md.append("- `%s` calls: %s<br>answer: %s" % (i["id"], calls.replace("|", "/"),
                                                             (i["text"] or "").replace("\n", " ").replace("|", "/")[:400]))
        md += ["", "<details><summary>All answers, for review</summary>", ""]
        for i in sorted(items, key=lambda i: i["id"]):
            md.append("#### %s\n\n<div dir=\"rtl\">\n\n%s\n\n</div>\n" % (i["id"], i["text"] or "_(no text)_"))
        md.append("</details>")
        return rows, "\n".join(md)

    return run, summarize
