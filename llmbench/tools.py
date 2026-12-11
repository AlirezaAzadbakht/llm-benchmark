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
    fn("create_invoice", "Create an invoice.", {
        "customer": {"type": "object", "properties": {"name": S, "email": S}, "required": ["name", "email"]},
        "lines": {"type": "array", "items": {"type": "object", "properties": {"sku": S, "qty": {"type": "integer"}, "price": {"type": "number"}},
                                             "required": ["sku", "qty", "price"]}},
        "due_date": {"type": "string", "description": "YYYY-MM-DD"}}, ["customer", "lines"]),
]
# Near-miss decoys: real catalogs are big and full of look-alikes. None of them is the right answer to any case below.
TOOLS += [fn(n, d, {k: S for k in a}, a[:1]) for n, d, a in [
    ("get_weather_forecast", "Weather forecast for the coming days (not current conditions).", ["city", "days"]),
    ("get_weather_history", "Weather on a past date.", ["city", "date"]),
    ("get_air_quality", "Air quality index for a city.", ["city"]),
    ("search_hotels", "Search hotels.", ["city", "check_in", "nights"]),
    ("search_trains", "Search train connections.", ["origin", "destination", "date"]),
    ("get_flight_status", "Live status of a flight by flight number.", ["flight_number"]),
    ("book_flight", "Book a flight id returned by search_flights.", ["flight_id"]),
    ("create_task", "Add a to-do item.", ["title", "due"]),
    ("update_event", "Move an existing calendar event.", ["event_id", "start"]),
    ("cancel_event", "Cancel a calendar event.", ["event_id"]),
    ("draft_email", "Save an email as a draft without sending it.", ["to", "subject", "body"]),
    ("reply_email", "Reply to a received email by message id.", ["message_id", "body"]),
    ("send_sms", "Send a text message to a phone number.", ["phone", "text"]),
    ("send_slack_message", "Post to a Slack channel.", ["channel", "text"]),
    ("get_exchange_rate", "Today's exchange rate between two currencies (no amount).", ["from_currency", "to_currency"]),
    ("lookup_customer", "Look up a customer by customer id.", ["customer_id"]),
    ("lookup_invoice", "Look up an existing invoice by invoice id.", ["invoice_id"]),
    ("refund_order", "Refund an order.", ["order_id", "amount"]),
    ("get_thermostat", "Read a room's current temperature setting.", ["room"]),
    ("set_lights", "Set a room's light level.", ["room", "level"]),
]]
U = lambda t: {"role": "user", "content": t}


def call(name, args, cid="c1"):
    return {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}


def lines(*want):
    """Invoice lines as an unordered set of (sku, qty, price)."""
    return lambda v: sorted((synth.normalize(l["sku"]), float(l["qty"]), float(l["price"])) for l in v) == sorted(want)


BODY = 'Hi team,\nplease set "retries": 3 in {"net": {"retries": 3}} and don\'t use C:\\temp.\nمرسی'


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
    ("nested_args", [U("Create an invoice for Lena Ortiz (lena@ortiz.io): 3 x SKU-A1 at 19.99 and 1 x SKU-Z9 at 250, due 2026-07-01.")],
     [("create_invoice", {"customer": lambda v: synth.normalize(v["name"]) == "lena ortiz" and v["email"] == "lena@ortiz.io",
                          "lines": lines(("sku-a1", 3, 19.99), ("sku-z9", 1, 250)), "due_date": "2026-07-01"})]),
    ("escaping_args", [U("Send an email to ops@x.io with subject 'Config fix' and exactly this body (keep the line breaks):\n" + BODY)],
     [("send_email", {"to": "ops@x.io", "body": lambda v: v.strip() == BODY})]),
    ("parallel_4", [U("What's the weather right now in Oslo, Cairo, Lima and Perth?")],
     [("get_weather", {"city": c}) for c in ("oslo", "cairo", "lima", "perth")]),
    ("refers_to_turn_1", [U("My work email is mina@corp.io, remember it."), {"role": "assistant", "content": "Got it."},
                          U("What's 15% of 80?"), {"role": "assistant", "content": "12."},
                          U("Weather in Rome?"), {"role": "assistant", "content": None, "tool_calls": [call("get_weather", {"city": "Rome"})]},
                          {"role": "tool", "tool_call_id": "c1", "content": '{"temp_c": 18, "sky": "sunny"}'},
                          {"role": "assistant", "content": "It's 18°C and sunny in Rome."},
                          U("Email that weather to my work email with the subject 'Rome weather'.")],
     [("send_email", {"to": "mina@corp.io", "subject": "rome weather", "body": lambda v: "18" in v})]),
    ("fa_invoice", [U("یک فاکتور برای سارا کریمی (sara@karimi.ir) صادر کن: ۲ عدد SKU-F1 به قیمت ۱۲۰ و ۵ عدد SKU-F2 به قیمت ۴۰.")],
     [("create_invoice", {"customer": lambda v: "سارا" in v["name"] and v["email"] == "sara@karimi.ir",
                          "lines": lines(("sku-f1", 2, 120), ("sku-f2", 5, 40))})]),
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
