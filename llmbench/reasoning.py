"""Reasoning effort: which `reasoning_effort` values the endpoint accepts (plain, and streamed with tools the way the
apps call it) and whether the knob changes how much the model thinks. The app-fit suites ask it which efforts to run at."""
import re, threading, time

from .client import APIError

PROBED = ["default", "none", "minimal", "low", "medium", "high", "xhigh"]  # default = the field is not sent
AUTO = ["none", "low", "medium", "high"]  # --efforts auto sweeps these, when accepted and when they change anything
TOKENS = 16384  # the apps send no max_tokens: a reasoning model must not be cut by the bench's own --max-tokens
_LOCK = threading.RLock()  # the reasoning suite and four app suites ask from parallel threads: probe once
_REJECT = re.compile(r"reasoning|effort|think", re.I)

# Hard enough that a model thinks longer at a higher effort (an easy one reads the same at low and high), short to grade.
PUZZLE = "How many whole numbers from 1 to 1000 are divisible by 3 or by 5, but not by 7? Reply with the number only."
ANSWER = "401"
TOOL = [{"type": "function", "function": {
    "name": "convert_currency", "description": "Convert an amount of money between currencies at today's rate.",
    "parameters": {"type": "object", "properties": {"amount": {"type": "number"}, "from": {"type": "string"}, "to": {"type": "string"}},
                   "required": ["amount", "from", "to"]}}}]
TOOL_ASK = "How many euros is 250 US dollars today? Use the tool."


def kw(effort):
    return {} if effort == "default" else {"reasoning_effort": effort}


def rejected(e):
    """The error text if e is the server refusing the reasoning setting (not the model failing), else None."""
    if isinstance(e, APIError) and e.status in (400, 422) and _REJECT.search(e.body or ""):
        return str(e)[:300]
    return None


def _one(ctx, case):
    effort, mode = case
    t0 = time.perf_counter()
    msgs = [{"role": "user", "content": PUZZLE if mode == "plain" else TOOL_ASK}]
    try:
        if mode == "plain":
            r = ctx.client.chat(msgs, max_tokens=max(ctx.max_tokens, TOKENS), **kw(effort))
            ok, rt, ct = bool(re.search(r"(?<!\d)%s(?!\d)" % ANSWER, r["text"])), (r["usage"].get("completion_tokens_details") or {}).get("reasoning_tokens"), r["usage"].get("completion_tokens")
        else:
            r = ctx.client.stream_chat(msgs, retries=3, max_tokens=max(ctx.max_tokens, TOKENS), tools=TOOL, **kw(effort))
            ok = any((c.get("function") or {}).get("name") == "convert_currency" for c in r["tool_calls"])
            rt, ct = r["reasoning_tokens"], r["completion_tokens"]
    except APIError as e:
        return {"effort": effort, "mode": mode, "accepted": False, "ok": False, "error": str(e)[:300], "about_reasoning": bool(rejected(e))}
    return {"effort": effort, "mode": mode, "accepted": True, "ok": ok, "reasoning_tokens": rt, "completion_tokens": ct,
            "seconds": round(time.perf_counter() - t0, 2), "reply": (r["text"] or "")[:200]}


def run(ctx):
    with _LOCK:
        ctx.map("reasoning", [("effort:%s:%s" % (e, m), (e, m)) for e in PROBED for m in ("plain", "tools")], lambda c: _one(ctx, c))


def _spend(items):
    """(what was counted, {effort: tokens}) over accepted plain probes that named an effort."""
    ok = [i for i in items if i.get("mode") == "plain" and i.get("accepted") and i.get("effort") != "default"]
    if any(i.get("reasoning_tokens") is not None for i in ok):
        return "reasoning tokens", {i["effort"]: i.get("reasoning_tokens") or 0 for i in ok}
    return "completion tokens", {i["effort"]: i.get("completion_tokens") or 0 for i in ok}


def effective(items):
    """True if the effort visibly changes thinking, False if the knob is ignored, None with fewer than 2 efforts.
    ponytail: one puzzle per effort and a 1.5x token ratio; add probe prompts if a noisy server fools it."""
    _, n = _spend(items)
    if len(n) < 2:
        return None
    lo, hi = min(n.values()), max(n.values())
    return hi > 0 and (lo == 0 or hi >= 1.5 * lo)


def efforts(ctx):
    """The efforts the app suites run at, worked out once per run: --efforts auto, default, or a comma list."""
    with _LOCK:
        if getattr(ctx, "efforts", None) is None:
            want = getattr(ctx.args, "efforts", None) or "default"
            if want != "auto":
                ctx.efforts = [e.strip() for e in want.split(",") if e.strip()]
            else:
                run(ctx)
                its = [ctx.store.get("reasoning", "effort:%s:%s" % (e, m)) for e in PROBED for m in ("plain", "tools")]
                its = [i for i in its if i]
                acc = [e for e in AUTO if all((ctx.store.get("reasoning", "effort:%s:%s" % (e, m)) or {}).get("accepted") for m in ("plain", "tools"))]
                ctx.efforts = ["default"] + (acc if effective(its) else [])
                ctx.log("reasoning", "app suites run at: " + ", ".join(ctx.efforts))
        return ctx.efforts


def summarize(items, meta):
    by = {(i.get("effort"), i.get("mode")): i for i in items}
    mark = lambda i: "?" if i is None else "✓" if i["accepted"] else "✗"
    probed = PROBED + sorted({i.get("effort") for i in items} - set(PROBED) - {None})
    acc = " · ".join("%s %s/%s" % (e, mark(by.get((e, "plain"))), mark(by.get((e, "tools")))) for e in probed)
    what, n = _spend(items)
    eff = effective(items)
    if eff is None:
        effect = "unknown (fewer than 2 efforts accepted)"
    else:
        spent = ", ".join("%s %s" % (e, format(n[e], ",")) for e in PROBED if e in n)
        effect = ("yes" if eff else "no: accepted but ignored") + " (%s: %s)" % (what, spent)
    pa = [i for i in items if i.get("mode") == "plain"]
    rows = [("reasoning.accepted", "Reasoning effort accepted (plain / with tools)", acc,
             sum(1 for i in items if i["accepted"]) / max(1, len(items))),
            ("reasoning.effect", "Reasoning effort changes the model's thinking", effect, 1.0 if eff else 0.0)]
    md = ["Each effort is sent as `reasoning_effort` (default: not sent) on a short puzzle (plain call, answer %s) and on a "
          "streamed call with one tool, the shape the apps use. ✗ means the server refused the request. "
          "`--efforts auto` runs the app suites at default plus every accepted effort among %s, when the effort changes "
          "how much the model thinks.\n" % (ANSWER, ", ".join(AUTO)),
          "| effort | plain | tools | right answer (plain / tools) | reasoning tokens | completion tokens | s | error |",
          "|---|---|---|---|---|---|---|---|"]
    for e in probed:
        p, t = by.get((e, "plain")) or {}, by.get((e, "tools")) or {}
        md.append("| %s | %s | %s | %s / %s | %s | %s | %s | %s |" % (
            e, mark(p or None), mark(t or None), "yes" if p.get("ok") else "no", "yes" if t.get("ok") else "no",
            p.get("reasoning_tokens", ""), p.get("completion_tokens", ""), p.get("seconds", ""),
            (p.get("error") or t.get("error") or "").replace("|", "/")[:160]))
    if any(by.get((e, m)) is None for e in probed for m in ("plain", "tools")):
        md.append("\n? = no result: the request failed before an answer (e.g. HTTP 402 or a timeout) and is retried on the "
                  "next run. `--efforts auto` leaves such an effort out.")
    if pa and not any(i.get("ok") for i in pa if i["accepted"]):
        md.append("\nNo accepted effort got the puzzle right (%s)." % ANSWER)
    return rows, "\n".join(md)
