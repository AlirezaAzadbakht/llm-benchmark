#!/usr/bin/env python3
"""Offline self-test: helper asserts, then a full --quick run against a stdlib mock OpenAI server, a resume check and compare."""
import json, os, re, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.environ["FAKE_API_KEY"] = "sk-must-not-leak"  # before llmbench.agent builds the agent's env
from llmbench import agent, analysis, apps, bi_agent, docs_agent, evals, longctx, persian, rag, report, synth, tax_case, tax_law, tools  # noqa: E402
from llmbench.client import strip_think  # noqa: E402


def unit():
    assert synth.normalize("۱۲۳ ي ك") == "123 ی ک"
    assert synth.has("code **ZX\u20114417**", "ZX-4417"), "gpt-oss writes codes with a non-breaking hyphen"
    assert synth.numbers("2020\u20132021") == [2020, 2021], "an en dash is punctuation, not a minus sign"
    p, lo, hi = synth.wilson(50, 100)
    assert p == 0.5 and 0.39 < lo < 0.41 and 0.59 < hi < 0.61
    assert synth.degenerate("the same thing " * 40) and not synth.degenerate("A normal sentence that ends.")
    assert synth.extract_json('```json\n{"a": 1}\n```') == ({"a": 1}, False)
    assert synth.check_schema({"a": "x"}, {"type": "object", "required": ["a"], "properties": {"a": {"type": "integer"}}})
    assert strip_think("<think>hmm</think>hi") == "hi" and strip_think("hmm</think> hi") == "hi"
    assert evals.mcq_letter("so... Answer: **C**", 4) == "C" and evals.mcq_letter("Answer: J", 10) == "J"
    assert report.mcnemar(59, 12) < 1e-6 and 0.2 < report.mcnemar(35, 46) < 0.35 and report.mcnemar(0, 0) == 1.0
    ok, _, _ = tools.grade([{"function": {"name": "get_weather", "arguments": '{"city": "Lisbon"}'}}], "", [("get_weather", {"city": "lisbon"})])
    assert ok
    docs, q, ans, cites = rag.make_case("single5", "fa", 0)
    assert any(ans in d for _, d in docs) and rag.grade("پاسخ %s ماه است [doc-%d]" % (ans, cites[0]), ans, cites) == {"ok": True, "cited": True}
    assert not rag.grade("%s [doc-%d0]" % (ans, cites[0]), ans, cites)["cited"]  # doc-1 must not match doc-10
    docs, q, ans, cites = rag.make_case("multihop", "en", 0)
    assert len(cites) >= 2, "multi-hop answers may cite either hop"
    assert rag.grade("NOT FOUND", None, [])["ok"]
    for kind in rag.UNANSWERABLE:
        docs, q, ans, cites = rag.make_case(kind, "en", 0)
        assert ans is None and rag.grade("Vexa Router 41 has a 12-month warranty.", None, [])["hallucinated"]
    docs, q, ans, cites = rag.make_case("aggregate", "en", 0)
    assert len(docs) == 40 and rag.grade("It is %s [doc-%d]." % (ans, cites[0]), ans, cites) == {"ok": True, "cited": True}
    text, nd = longctx.build(4.0, "en", 4000, [0.1, 0.5, 0.9], "t", "aviation")
    assert text.count("aviation") == 3 and longctx.agg_score("\n".join(n["name"] for n in nd) + "\nCount: 3", nd) == 1.0
    assert longctx.agg_score("\n".join(n["name"] for n in nd) + "\nCount: 4", nd) == 0.75, "a wrong count must fail"
    bad = json.dumps({"to": "ops@x.io", "subject": "x", "body": tools.BODY.replace("\n", " ")})
    assert not tools.grade([{"function": {"name": "send_email", "arguments": bad}}], "", dict((c[0], c[2]) for c in tools.CASES)["escaping_args"])[0]
    check = dict((i, dict(c)) for i, _, c in persian.CONSTRAINED)
    assert check["kpi_table"]["table with 4 data rows"]("| شاخص | مقدار | هدف |\n|---|---|---|\n" + "| الف | ۱ | ۲ |\n" * 4)
    assert not check["kpi_table"]["Persian digits only"]("| فروش | 10 |") and check["priorities"]["5 numbered items"]("\n".join("%s. مورد" % d for d in "۱۲۳۴۵"))
    d = analysis.make_data(0, "en")
    assert analysis.grade_question("growth", "...\nAnswer: %.1f%%" % d["answers"]["growth"], d["answers"]["growth"])["ok"]
    assert not analysis.grade_question("q3drop", "Answer: Atlantis", d["answers"]["q3drop"])["ok"]
    r, p = d["hit"]
    brief = "\n".join(["- Biggest risk: %s %s fell in Q3 2025." % (analysis.REGION["en"][r], analysis.PRODUCT["en"][p]),
                       "- Margins held.", "- Costs tracked revenue.", "- Targets mostly met.", "- Recover that line first."])
    assert analysis.grade_briefing(brief, d, "en")["ok"]
    assert analysis.grade_briefing(brief.replace("Margins held", "Margins rose 94.6%"), d, "en")["invented"] == ["94.6%"]
    d = tempfile.mkdtemp()
    open(os.path.join(d, "a.py"), "w").write("def f():\n    return 1\n\nx = 2\n")
    ok, msg = agent.apply_patch("*** Begin Patch\n*** Update File: a.py\n@@ def f():\n-    return 1\n+    return 42\n"
                                "*** Add File: b.txt\n+hello\n*** End Patch", d)
    assert ok, msg
    assert "return 42" in open(os.path.join(d, "a.py")).read() and open(os.path.join(d, "b.txt")).read() == "hello\n"
    assert agent.patch_of(["bash", "-lc", "apply_patch <<'EOF'\n*** Begin Patch\n*** End Patch\nEOF"])[0].startswith("*** Begin")
    st = {"tool_calls": 0, "malformed": 0, "cmd_errors": 0}
    assert "sk-must-not-leak" not in agent.exec_tool("shell", {"command": ["printenv"]}, d, st), "API keys leak into agent commands"
    apps_unit()
    print("unit asserts ok")


def apps_unit():
    """App-fit graders: a right answer passes, a fabricated citation / number / link fails."""
    t = lambda text, sources="", calls=(): {"text": text, "sources": sources, "calls": list(calls)}
    rows = [{"run_id": "r1", "rows": [list(r) for r in bi_agent.GOLD["by_prov"]]}]
    src = json.dumps(rows, ensure_ascii=False)
    good = "\n".join("- %s: %s ریال [[run:r1]]" % (n, format(v, ",")) for n, v in bi_agent.GOLD["by_prov"])
    checks = dict((c[0], c[4]) for c in bi_agent.CASES)["join_total"][1:]  # all but SQL_RUN (needs a live trace)
    assert not apps.grade(t(good, src), checks), apps.grade(t(good, src), checks)
    assert apps.grade(t(good.replace("r1", "r9"), src), checks) == ["cites real [[run:id]]"]
    n, v = bi_agent.GOLD["by_prov"][0]
    assert apps.has_value("%s: %.2f میلیارد ریال" % (n, v / 1e9), v) and not apps.has_value("%s: %d ریال" % (n, v // 10), v)
    assert apps.grade(t("کل فروش ۱٫۸ تریلیون ریال", src), [bi_agent.NO_TRILLION])
    assert bi_agent.rowset(bi_agent.db().execute(bi_agent.BY_PROV_SQL).fetchall()) == bi_agent.rowset(bi_agent.GOLD["by_prov"])
    assert bi_agent.world("x")["run_sql"]({"sql": "delete from ord_hdr"})["error"], "writes must be refused"
    assert apps.invented("فروش ۸۴۲٬۳۱۵٬۰۰۰٬۰۰۰ ریال بود و ۳۵ سفارش بیشتر لغو شد.", bi_agent.DIGEST_USER) == [35.0]
    assert not apps.invented("فروش ۸۴۲ میلیارد ریال در ۱۴۰۴/۰۳/۱۵ و ۷٫۵ درصد افت.", bi_agent.DIGEST_USER)
    ksrc = json.dumps(docs_agent.PASSAGES, ensure_ascii=False)
    assert not apps.grade(t("سقف فعلی ۳٬۱۷۰٬۰۰۰ ریال است [[K3]].", ksrc), [docs_agent.K, apps.value(3170000)])
    assert apps.grade(t("۳٬۱۷۰٬۰۰۰ ریال [[K99]]", ksrc), [docs_agent.K]) == ["cites real [[K…]]"]
    assert not apps.grade(t("در اسناد پیوست‌شده پیدا نشد."), [apps.ABSTAINS, apps.NOT_NONEXISTENT])
    assert apps.grade(t("چنین مزایایی وجود ندارد."), [apps.NOT_NONEXISTENT])
    assert [r["ref"] for r in docs_agent.world("x")["search_knowledge"]({"query": "کالای باز نشده را تا چند روز پس می‌دهند"})["results"]][0] == "K9"
    lsrc = json.dumps(tax_law.PASSAGES, ensure_ascii=False)
    ok = "جریمه ۱۳ درصد مالیات است ([ماده ۱۷۲](/laws/qmm-eslahi-1404#m172)). مهلت اعتراض تا ۹ مهر ۱۴۰۵ است."
    assert not apps.grade(t(ok, lsrc), [tax_law.LINK, apps.value(13), apps.date(1405, 7, 9), apps.NO_FAKE_ARTICLES])
    assert apps.grade(t(ok.replace("qmm-eslahi-1404", "qmm-1404").replace("۱۷۲", "۱۹۹"), lsrc), [tax_law.LINK, apps.NO_FAKE_ARTICLES]) == \
        ["links exact returned URLs", "no invented article numbers"]
    assert apps.grade(t("مهلت تا ۱۴۰۵/۰۷/۱۰"), [apps.date(1405, 7, 9)])
    review = {"summary": "x", "suggestions": [
        {"title": "a", "category": "exemption", "tax_effect": 60000000, "rationale": "r", "risk": "low"},
        {"title": "b", "category": "consistency", "tax_effect": "-۸٬۷۵۰٬۰۰۰", "rationale": "r", "risk": "medium"}]}
    rc = dict((c[0], c[4]) for c in tax_case.CASES)["review_json"]
    assert not apps.grade(t(json.dumps(review, ensure_ascii=False)), rc)
    review["suggestions"][1]["tax_effect"] = 8750000  # sign flipped: a tax increase must be negative
    assert apps.grade(t(json.dumps(review)), rc) == ["penalty add-back: -8,750,000"]
    agg = tax_case.world("x")["aggregate_records"]({"entity": "expenses", "where": [{"field": "category", "value": "حمل و نقل"}],
                                                    "period": "۱۴۰۳", "metrics": [{"fn": "sum", "field": "amount"}]})
    assert agg["rows"][0]["sum_amount"] == tax_case.GOLD["transport"]
    assert tax_case.world("x")["get_record"]({"entity": "documents", "id": 902}) == {"error": "not_found"}
    note = "### دارایی‌ها\n| ساختمان | ۸٬۴۰۰٬۰۰۰٬۰۰۰ |\nجمع کل: ۱۲٬۲۹۷٬۰۰۰٬۰۰۰ ریال"
    assert apps.grade(t(note, tax_case.NOTE_USER), [apps.GROUNDED]) == ["no invented numbers"], "a computed total is invented"
    for mod in (bi_agent, docs_agent, tax_law, tax_case):
        ids = [c[0] for c in mod.CASES]
        assert len(ids) == len(set(ids)) and any(c[1] for c in mod.CASES), mod.__name__


# ---------- mock server ----------
def last_user(msgs):
    for m in reversed(msgs):
        if m.get("role") == "user":
            c = m.get("content")
            return c if isinstance(c, str) else " ".join(p.get("text", "") for p in c or [])
    return ""


def brain(msgs, body):
    """Plausible replies: cheats on needles and JSON so the scorers see real passes."""
    all_text = "\n".join(m["content"] if isinstance(m.get("content"), str) else "" for m in msgs)
    u = last_user(msgs)
    m = re.search(r"employee code of (.+?)\?", u) or re.search(r"کد کارمندی (.+?) چیست", u)
    if m:
        hit = re.search(re.escape(m.group(1)) + r" .*?((?:[A-Z]{2})-\d{4})", all_text)
        return hit.group(1) if hit else "unknown"
    if "Extract the person" in u:
        return json.dumps({"name": "Dana Whitlock", "age": 34, "skills": ["Rust", "SQL"], "level": "senior"})
    if "multiple choice" in u or "چندگزینه" in u:
        return "Thinking...\nAnswer: A"
    if "Solve the problem" in u:
        return "Answer: 42"
    if "secret word" in u.lower():
        return "MANGO"
    return "Hello from the mock model. " * 3


def app_brain(msgs, body):
    """bi_agent join_total, end to end: call run_sql, then answer from its rows. -> (calls, text) or None."""
    names = [t["function"]["name"] for t in body.get("tools") or []]
    if "run_sql" not in names or "به تفکیک استان" not in last_user(msgs):
        return None
    res = [json.loads(m["content"]) for m in msgs if m.get("role") == "tool"]
    if not res:
        return [{"id": "call_sql", "type": "function", "function": {"name": "run_sql", "arguments": json.dumps({"sql": bi_agent.BY_PROV_SQL})}}], None
    return None, " ".join("%s: %s ریال [[run:%s]]." % (n, v, res[-1]["run_id"]) for n, v in res[-1]["rows"])


class Mock(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    task_ids = {}

    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def sse(self, events):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        for e in events:
            self.wfile.write(("data: %s\n\n" % (e if isinstance(e, str) else json.dumps(e))).encode())
        self.close_connection = True

    def do_GET(self):
        if self.path == "/v1/models":
            return self.send(200, {"data": [{"id": "mock-model", "object": "model", "max_model_len": 32768}]})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/chat/completions":
            return self.chat(body)
        if self.path == "/v1/responses":
            return self.responses_api(body)
        self.send(404, {"error": "not found"})

    def chat(self, body):
        msgs = body["messages"]
        chars = sum(len(json.dumps(m, ensure_ascii=False)) for m in msgs)
        if chars > 32768 * 4:
            return self.send(400, {"error": {"message": "This model's maximum context length is 32768 tokens"}})
        if any(m.get("role") == "developer" for m in msgs):
            return self.send(400, {"error": {"message": "Conversation roles must alternate (mock template)"}})
        calls, text = None, brain(msgs, body)
        if body.get("tools") and msgs[-1].get("role") != "tool" and "weather" in last_user(msgs).lower():
            calls, text = [{"id": "call_1", "type": "function", "function": {"name": "get_weather", "arguments": '{"city": "Lisbon"}'}}], None
        calls, text = app_brain(msgs, body) or (calls, text)
        usage = {"prompt_tokens": 10 + chars // 4, "completion_tokens": 0}
        if not body.get("stream"):
            usage["completion_tokens"] = len((text or "").split())
            return self.send(200, {"choices": [{"message": {"role": "assistant", "content": text, "tool_calls": calls},
                                                "finish_reason": "stop"}], "usage": usage})
        words = (text or "").split(" ")[: min(body.get("max_tokens") or 32, 32)]
        ev = [{"choices": [{"delta": {"content": w + " "}}]} for w in words]
        for i, c in enumerate(calls or []):  # tool calls arrive in fragments: id + name first, arguments split in two
            a = c["function"]["arguments"]
            ev += [{"choices": [{"delta": {"tool_calls": [{"index": i, "id": c["id"], "type": "function",
                                                            "function": {"name": c["function"]["name"], "arguments": a[:7]}}]}}]},
                   {"choices": [{"delta": {"tool_calls": [{"index": i, "function": {"arguments": a[7:]}}]}}]}]
        usage["completion_tokens"] = len(words)
        ev += [{"choices": [{"delta": {}, "finish_reason": "tool_calls" if calls else "stop"}]}, {"choices": [], "usage": usage}, "[DONE]"]
        self.sse(ev)

    def responses_api(self, body):
        inp = body.get("input")
        inp = [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": inp}]}] if isinstance(inp, str) else inp
        texts = " ".join(c.get("text", "") for i in inp if i.get("type") == "message" for c in i.get("content") or [] if isinstance(c, dict))
        names = [t.get("name") for t in body.get("tools") or []]
        n_out = sum(1 for i in inp if i.get("type") == "function_call_output")
        items = []
        if "shell" in names:
            tid = next((v for k, v in self.task_ids.items() if k in texts), None)
            if n_out == 0 and tid:
                items.append(fcall("shell", {"command": ["bash", "-lc", "%s %s solve %s ." % (agent.PY, agent.TASKS, tid)]}))
            elif n_out == 1:
                patch = "*** Begin Patch\n*** Add File: notes.txt\n+done by mock\n*** End Patch"
                items.append(fcall("shell", {"command": ["bash", "-lc", "apply_patch <<'EOF'\n%s\nEOF" % patch]}))
            else:
                items.append(msg("Done."))
        elif "get_weather" in names and not n_out:
            items += [fcall("get_weather", {"city": c}, "call_%s" % c) for c in ("Paris", "Rome") if c in texts]
        elif n_out:
            items.append(msg("It is 23 degrees and sunny."))
        elif "PINEAPPLE" in (body.get("instructions") or ""):
            items.append(msg("PINEAPPLE"))
        elif "MANGO" in texts:
            items.append(msg("MANGO"))
        else:
            items.append(msg("Hello!"))
        resp = {"id": "resp_1", "object": "response", "status": "completed", "output": items, "usage": {"total_tokens": 50}}
        if not body.get("stream"):
            return self.send(200, resp)
        ev = [{"type": "response.created", "response": dict(resp, output=[], status="in_progress")}]
        for it in items:
            if it["type"] == "message":
                ev.append({"type": "response.output_text.delta", "delta": it["content"][0]["text"]})
            ev.append({"type": "response.output_item.done", "item": it})
        ev.append({"type": "response.completed", "response": resp})
        self.sse(ev)


def fcall(name, args, cid="call_x"):
    return {"type": "function_call", "name": name, "arguments": json.dumps(args), "call_id": cid, "id": "fc_1", "status": "completed"}


def msg(text):
    return {"type": "message", "role": "assistant", "id": "msg_1", "status": "completed", "content": [{"type": "output_text", "text": text}]}


def bench(*args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "bench.py")] + list(args), capture_output=True, text=True, timeout=1200)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-4000:])
    assert r.returncode == 0, "bench.py %s failed" % (args,)
    return r


def items(out):
    with open(os.path.join(out, "items.jsonl"), encoding="utf-8") as f:
        return [json.loads(l) for l in f]


def main():
    unit()
    agent.ensure_pyenv()
    tasks = json.loads(subprocess.run([agent.PY, agent.TASKS, "list"], capture_output=True, text=True, check=True, env=agent.PYENV_ENV).stdout)
    Mock.task_ids = {t["prompt"]: t["id"] for t in tasks}
    assert subprocess.run([agent.PY, agent.TASKS, "selftest"], capture_output=True, env=agent.PYENV_ENV).returncode == 0, "agent task checkers broken"
    print("agent task checkers ok")

    ThreadingHTTPServer.request_queue_size = 256  # default listen backlog of 5 resets connections under the overload test
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Mock)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/v1" % srv.server_address[1]
    out = tempfile.mkdtemp(prefix="bench-test-")
    try:
        bench("run", "--url", url, "--quick", "--out", out, "--workers", "16")
        its = items(out)
        suites = {i["suite"] for i in its}
        assert suites == {"perf", "chat", "json", "tools", "persian", "rag", "analysis", "longctx", "evals", "agent",
                          "bi_agent", "docs_agent", "tax_law", "tax_case"}, suites
        by = {(i["suite"], i["id"]): i for i in its}
        assert by[("perf", "single")]["counted"] == "usage" and by[("perf", "conc-1")]["sla_ok"]
        assert by[("perf", "mixed-1")]["sla_ok"] and by[("perf", "shared-1")]["sla_ok"], (by[("perf", "mixed-1")], by[("perf", "shared-1")])
        o = by[("perf", "overload")]
        assert o["errors"] == 0 and o["after_ok"] and o["alone"] == [4, 4] and o["under"][1] and o["under"][0] == o["under"][1], o
        assert by[("chat", "shape:developer_role")]["accepted"] is False and by[("chat", "shape:baseline")]["ok"]
        assert by[("longctx", "en-4096-d50")]["score"] == 1.0, by[("longctx", "en-4096-d50")]
        assert by[("json", "json_schema:person")]["ok"] and by[("tools", "weather_basic")]["ok"]
        assert by[("bi_agent", "join_total")]["ok"], by[("bi_agent", "join_total")]  # streamed tool call -> real SQL -> grounded answer
        assert not any(i["critical"] is False for i in its if i["suite"] in ("bi_agent", "tax_case")), "--quick runs critical cases only"
        assert all(i["ok"] for i in its if i["id"].startswith("api:") and i["codex_needs"]), [i for i in its if i["id"].startswith("api:")]
        ag = [i for i in its if i["id"].startswith("task:")]
        assert ag and all(i["ok"] and i["mode"] == "responses" and i["turns"] == 3 for i in ag), ag
        assert os.path.exists(os.path.join(out, "agent", "code_fix", "notes.txt")), "apply_patch through shell did not run"
        rep = open(os.path.join(out, "report.md"), encoding="utf-8").read()
        assert "Codex-ready (Responses API) | yes" in rep and "Persian responses for review" in rep, rep[:1500]
        for row in ("Business analysis on a data table", "Persian instructions, every constraint kept", "Long-context aggregation",
                    "SuperGPQA hard", "Agent tokens per task", "Max concurrent users, mixed traffic", "Longest pause mid-reply",
                    "Right answers under overload", "Serves a new user right after overload"):
            assert row in rep, row
        print("end-to-end quick run ok (%d items)" % len(its))

        # resume: drop the second half of the results, rerun, expect the same ids exactly once
        lines = open(os.path.join(out, "items.jsonl"), encoding="utf-8").read().splitlines()
        open(os.path.join(out, "items.jsonl"), "w", encoding="utf-8").write("\n".join(lines[: len(lines) // 2]) + "\n{torn")
        bench("run", "--url", url, "--quick", "--out", out, "--suites", "chat,json,tools,persian,rag,evals,longctx")
        again = [(i["suite"], i["id"]) for i in items_tolerant(out)]
        want = {(i["suite"], i["id"]) for i in its if i["suite"] in ("chat", "json", "tools", "persian", "rag", "evals", "longctx")}
        assert len(again) == len(set(again)), "duplicate ids after resume"
        assert want <= set(again), "missing ids after resume: %s" % list(want - set(again))[:5]
        print("resume ok")

        # --redo: the chosen suite runs again from scratch, the others are kept untouched
        before = {(i["suite"], i["id"]): dict(i, stale=True) for i in items_tolerant(out)}
        with open(os.path.join(out, "items.jsonl"), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(i, ensure_ascii=False) + "\n" for i in before.values())
        bench("run", "--url", url, "--quick", "--out", out, "--suites", "longctx", "--redo")
        after = items_tolerant(out)
        keys = [(i["suite"], i["id"]) for i in after]
        assert len(keys) == len(set(keys)) and set(keys) == set(before), "redo changed the set of cases"
        assert all(i == before[(i["suite"], i["id"])] for i in after if i["suite"] != "longctx"), "redo touched other suites"
        assert not any(i.get("stale") for i in after if i["suite"] == "longctx"), "longctx was not re-run"
        print("redo ok")

        r = bench("compare", out, out)
        assert "Codex-ready" in r.stdout and "Can these runs be told apart?" in r.stdout and "| evals.mmlu_pro |" in r.stdout
        print("compare ok")
    finally:
        srv.shutdown()
        shutil.rmtree(out, ignore_errors=True)
        if os.path.exists("compare.md"):
            os.remove("compare.md")
    print("ALL OK")


def items_tolerant(out):
    res = []
    with open(os.path.join(out, "items.jsonl"), encoding="utf-8") as f:
        for l in f:
            try:
                res.append(json.loads(l))
            except ValueError:
                pass
    return res


if __name__ == "__main__":
    main()
