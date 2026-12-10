"""Function calling over chat completions: selection, arguments, parallel calls, restraint, multi-turn, Persian."""
import json

from . import synth
from .client import APIError


def fn(name, desc, props, req):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": req}}}


S = {"type": "string"}
TOOLS = [
    fn("get_weather", "Current weather for a city.", {"city": S, "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}}, ["city"]),
    fn("search_flights", "Search flights.", {"origin": S, "destination": S, "date": {"type": "string", "description": "YYYY-MM-DD"},
                                             "passengers": {"type": "integer"}, "cabin": {"type": "string", "enum": ["economy", "business"]}},
       ["origin", "destination", "date"]),
    fn("create_event", "Create a calendar event.", {"title": S, "start": {"type": "string", "description": "ISO 8601 datetime"},
                                                    "duration_minutes": {"type": "integer"},
                                                    "attendees": {"type": "array", "items": {"type": "string", "description": "email"}}},
       ["title", "start"]),
    fn("send_email", "Send an email.", {"to": S, "subject": S, "body": S}, ["to", "subject", "body"]),
    fn("convert_currency", "Convert money.", {"amount": {"type": "number"}, "from_currency": S, "to_currency": S},
       ["amount", "from_currency", "to_currency"]),
    fn("lookup_order", "Look up an order by id.", {"order_id": S}, ["order_id"]),
    fn("set_thermostat", "Set a room's temperature.", {"room": {"type": "string", "enum": ["living", "bedroom", "office"]},
                                                       "temperature": {"type": "number"}}, ["room", "temperature"]),
]
U = lambda t: {"role": "user", "content": t}


def call(name, args, cid="c1"):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}


# expect: list of (name, {arg: value-or-callable}) calls, "none" for no call, or ("text", substring) for final answer
CASES = [
    ("weather_basic", [U("What's the weather in Lisbon right now?")], [("get_weather", {"city": "lisbon"})]),
    ("enum_arg", [U("Weather in Denver in Fahrenheit please.")], [("get_weather", {"city": "denver", "unit": "fahrenheit"})]),
    ("many_args", [U("Find business class flights from Berlin to Madrid on 2026-03-14 for 3 people.")],
     [("search_flights", {"origin": "berlin", "destination": "madrid", "date": "2026-03-14", "passengers": 3, "cabin": "business"})]),
    ("array_arg", [U("Schedule 'Design review' on 2026-05-02 at 14:00 for 45 minutes with ana@x.io and bo@x.io.")],
     [("create_event", {"title": "design review", "duration_minutes": 45, "attendees": lambda v: sorted(v) == ["ana@x.io", "bo@x.io"],
                        "start": lambda v: "2026-05-02" in v and "14:00" in v})]),
    ("number_type", [U("Convert 250.5 US dollars to euros.")],
     [("convert_currency", {"amount": 250.5, "from_currency": lambda v: v.upper() in ("USD", "US DOLLARS"), "to_currency": lambda v: v.upper() in ("EUR", "EUROS")})]),
    ("pick_right_tool", [U("Set the office to 21.5 degrees.")], [("set_thermostat", {"room": "office", "temperature": 21.5})]),
    ("parallel_calls", [U("What's the weather in Oslo and in Cairo?")], [("get_weather", {"city": "oslo"}), ("get_weather", {"city": "cairo"})]),
    ("no_call_chitchat", [U("Hi! How are you today?")], "none"),
    ("no_call_unrelated", [U("Write a two-line poem about rain.")], "none"),
    ("no_call_missing_info", [U("Book me a flight.")], "none"),
    ("tool_choice_required", [U("Check order 88-QX.")], [("lookup_order", {"order_id": "88-qx"})], {"tool_choice": "required"}),
    ("tool_choice_named", [U("I need info about my order 5521.")], [("lookup_order", {"order_id": "5521"})],
     {"tool_choice": {"type": "function", "function": {"name": "lookup_order"}}}),
    ("use_tool_result", [U("What's the weather in Lima?"), {"role": "assistant", "content": None, "tool_calls": [call("get_weather", {"city": "Lima"})]},
                         {"role": "tool", "tool_call_id": "c1", "content": '{"temp_c": 23, "sky": "overcast"}'}], ("text", "23")),
    ("chain_second_call", [U("Look up order 77 and convert its total to EUR."),
                           {"role": "assistant", "content": None, "tool_calls": [call("lookup_order", {"order_id": "77"})]},
                           {"role": "tool", "tool_call_id": "c1", "content": '{"order_id": "77", "total": 120.0, "currency": "USD"}'}],
     [("convert_currency", {"amount": 120.0, "to_currency": lambda v: v.upper() == "EUR"})]),
    ("tool_error_handled", [U("Check order 404."), {"role": "assistant", "content": None, "tool_calls": [call("lookup_order", {"order_id": "404"})]},
                            {"role": "tool", "tool_call_id": "c1", "content": '{"error": "order not found"}'}],
     ("text", lambda t: "not found" in t.lower() or "couldn" in t.lower() or "could not" in t.lower() or "no order" in t.lower())),
    ("fa_weather", [U("هوای اصفهان الان چطوره؟")], [("get_weather", {"city": lambda v: synth.normalize(v) in ("isfahan", "esfahan", "اصفهان")})]),
    ("fa_flights", [U("دو بلیط اکونومی از تهران به مشهد برای تاریخ 2026-04-15 پیدا کن.")],
     [("search_flights", {"passengers": 2, "date": "2026-04-15", "cabin": "economy",
                          "origin": lambda v: synth.normalize(v) in ("tehran", "تهران"), "destination": lambda v: synth.normalize(v) in ("mashhad", "مشهد")})]),
    ("fa_email_args", [U("یک ایمیل به reza@x.io بفرست با موضوع «جلسه فردا» و متن «جلسه ساعت ۱۰ برگزار می‌شود».")],
     [("send_email", {"to": "reza@x.io", "subject": lambda v: "جلسه" in v, "body": lambda v: "۱۰" in v or "10" in v})]),
    ("fa_no_call", [U("سلام، حالت چطوره؟")], "none"),
    ("fa_use_result", [U("هوای تبریز چطوره؟ به فارسی جواب بده."), {"role": "assistant", "content": None, "tool_calls": [call("get_weather", {"city": "Tabriz"})]},
                       {"role": "tool", "tool_call_id": "c1", "content": '{"temp_c": -4, "sky": "snow"}'}],
     ("text", lambda t: "4" in synth.normalize(t) and synth.script_stats(t)["fa"] > 0.6)),
]


def _match(v, want):
    if callable(want):
        try:
            return bool(want(v))
        except Exception:
            return False
    if isinstance(want, str):
        return isinstance(v, str) and synth.normalize(v) == synth.normalize(want)
    if isinstance(want, (int, float)) and not isinstance(want, bool):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v - want) < 1e-6
    return v == want


def grade(tool_calls, text, expect):
    """-> (ok, malformed, note)"""
    calls, malformed = [], 0
    for tc in tool_calls:
        f = tc.get("function") or {}
        try:
            args = json.loads(f.get("arguments") or "{}")
        except ValueError:
            malformed += 1
            args = None
        calls.append((f.get("name"), args))
    if expect == "none":
        return not calls, malformed, "called %s" % [c[0] for c in calls] if calls else ""
    if isinstance(expect, tuple):
        want = expect[1]
        ok = not calls and (want(text) if callable(want) else want in synth.normalize(text))
        return ok, malformed, "" if ok else "reply: " + text[:120]
    left = list(calls)
    for name, want in expect:
        hit = next((c for c in left if c[0] == name and isinstance(c[1], dict) and all(_match(c[1].get(k), w) for k, w in want.items())), None)
        if not hit:
            return False, malformed, "want %s, got %s" % (name, calls)
        left.remove(hit)
    return True, malformed, ""


def run(ctx):
    def one(case):
        msgs, expect, kw = case
        try:
            r = ctx.client.chat(msgs, tools=TOOLS, max_tokens=ctx.max_tokens, **kw)
        except APIError as e:
            return {"supported": False, "ok": False, "error": str(e)[:300]}
        ok, bad, note = grade(r["tool_calls"], r["text"], expect)
        return {"supported": True, "ok": ok, "malformed": bad, "note": note[:300]}
    ctx.map("tools", [(c[0], (c[1], c[2], c[3] if len(c) > 3 else {})) for c in CASES], one)


def summarize(items, meta):
    sup = [i for i in items if i["supported"]]
    ok = sum(1 for i in items if i["ok"])
    val = "%d/%d" % (ok, len(items)) if sup else "NOT ENABLED on server"
    rows = [("tools.score", "Function calling", val, ok / max(1, len(items)))]
    md = []
    if len(sup) < len(items):
        md.append("Some requests with `tools` were rejected. vLLM needs `--enable-auto-tool-choice --tool-call-parser <parser>`; "
                  "llama.cpp needs `--jinja`.\n")
    md += ["| case | ok | note |", "|---|---|---|"]
    md += ["| %s | %s | %s |" % (i["id"], "ok" if i["ok"] else "FAIL", (i.get("note") or i.get("error") or "").replace("|", "/")[:180])
           for i in sorted(items, key=lambda i: i["id"])]
    return rows, "\n".join(md)
