"""Codex-style agent tests: Responses API conformance, then an emulated Codex loop on Excel/PowerPoint/code tasks.

The loop mirrors what Codex CLI sends a third-party model: its default base instructions (agent/codex_prompt.md), the
`shell` tool (argv array; `apply_patch` is invoked through it), `update_plan`, a skills list, and an environment
context message, over /v1/responses with store=false and full-history replay. If the endpoint fails conformance,
it falls back to chat completions so the model is still measured.
"""
import glob, json, os, platform, re, shutil, signal, statistics, subprocess, tarfile, time

from .client import AccountError, APIError, output_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYENV = os.path.join(ROOT, ".cache", "pyenv")
PY = os.path.join(PYENV, "python", "bin", "python3")
TASKS = os.path.join(ROOT, "agent", "tasks.py")
MAX_TURNS = 30
# Model-written commands run with this env: no API keys/tokens/passwords, and no ~/.local packages leaking into the bundle.
PYENV_ENV = dict({k: v for k, v in os.environ.items() if not re.search(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL", k, re.I)},
                 PYTHONNOUSERSITE="1")

SHELL = {"type": "function", "name": "shell", "description": "Runs a shell command and returns its output.", "strict": False,
         "parameters": {"type": "object", "properties": {
             "command": {"type": "array", "items": {"type": "string"}, "description": "The command to execute"},
             "workdir": {"type": "string", "description": "The working directory to execute the command in"},
             "timeout_ms": {"type": "number", "description": "The timeout for the command in milliseconds"}},
             "required": ["command"], "additionalProperties": False}}
PLAN = {"type": "function", "name": "update_plan", "strict": False,
        "description": "Updates the task plan.\nProvide an optional explanation and a list of plan items, each with a step and status.\n"
                       "At most one step can be in_progress at a time.",
        "parameters": {"type": "object", "properties": {
            "explanation": {"type": "string"},
            "plan": {"type": "array", "items": {"type": "object", "properties": {
                "step": {"type": "string"}, "status": {"type": "string", "description": "One of: pending, in_progress, completed"}},
                "required": ["step", "status"], "additionalProperties": False}}},
            "required": ["plan"], "additionalProperties": False}}
WEATHER = {"type": "function", "name": "get_weather", "description": "Get the current weather for a city.",
           "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}


def chat_tool(t):
    return {"type": "function", "function": {k: t[k] for k in ("name", "description", "parameters")}}


def umsg(text, role="user"):
    return {"type": "message", "role": role, "content": [{"type": "input_text", "text": text}]}


# ---------- bundled Python ----------
class _Cat:
    """Read several files as one stream (the bundle is split into <50MB parts for git)."""

    def __init__(self, paths):
        self.fs = [open(p, "rb") for p in paths]

    def read(self, n=-1):
        out = b""
        while self.fs and (n < 0 or len(out) < n):
            b = self.fs[0].read(-1 if n < 0 else n - len(out))
            if not b:
                self.fs.pop(0).close()
            out += b
        return out


def ensure_pyenv():
    if os.path.exists(PY):
        return
    if platform.machine() != "x86_64":
        raise RuntimeError("agent suite bundles an x86_64 Python; this box is %s" % platform.machine())
    parts = sorted(glob.glob(os.path.join(ROOT, "vendor", "pyenv-x86_64.tar.xz.part-*")))
    if not parts:
        raise RuntimeError("vendor/pyenv-x86_64.tar.xz.part-* missing (run make vendor on a dev machine)")
    tmp = PYENV + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    with tarfile.open(fileobj=_Cat(parts), mode="r|xz") as tf:
        kw = {"filter": "tar"} if hasattr(tarfile, "tar_filter") else {}
        tf.extractall(tmp, **kw)
    shutil.rmtree(PYENV, ignore_errors=True)
    os.rename(tmp, PYENV)


def skills_text():
    lines = []
    for f in sorted(glob.glob(os.path.join(ROOT, "agent", "skills", "*", "SKILL.md"))):
        text = open(f, encoding="utf-8").read()
        head = text.split("---")[1] if text.startswith("---") else ""
        meta = dict((k.strip(), v.strip().strip('"')) for k, v in (l.split(":", 1) for l in head.splitlines() if ":" in l))
        lines.append("- %s: %s (file: %s)" % (meta.get("name", "?"), meta.get("description", ""), f))
    if not lines:
        return ""
    return ("## Skills\nA skill is a set of local instructions to follow that is stored in a `SKILL.md` file. Below is the list of skills "
            "that can be used. Each entry includes a name, description, and file path so you can open the source for full instructions "
            "when using a specific skill.\n### Available skills\n" + "\n".join(lines) +
            "\n### How to use skills\n- If the task clearly matches a skill's description, use that skill: open its SKILL.md and read "
            "only enough to follow the workflow.\n")


ENV_NOTE = ("Environment: Linux, bash. `python3` is Python 3.12 with openpyxl, pandas, python-pptx, XlsxWriter and matplotlib installed. "
            "LibreOffice, Node.js and network access are not available, and nothing can be installed. Work only inside the current directory.")


def env_context(ws):
    return ("<environment_context>\n  <cwd>%s</cwd>\n  <approval_policy>never</approval_policy>\n  <sandbox_mode>danger-full-access"
            "</sandbox_mode>\n  <network_access>restricted</network_access>\n  <shell>bash</shell>\n</environment_context>" % ws)


# ---------- apply_patch (Codex patch format) ----------
def apply_patch(patch, cwd):
    """Apply a Codex '*** Begin Patch' patch. Returns (ok, message)."""
    lines = patch.strip("\n").splitlines()
    if not lines or lines[0].strip() != "*** Begin Patch" or lines[-1].strip() != "*** End Patch":
        return False, "Invalid patch: must start with '*** Begin Patch' and end with '*** End Patch'"
    done, body = [], lines[1:-1]

    def path(rel):
        full = os.path.normpath(os.path.join(cwd, rel))
        if not full.startswith(os.path.normpath(cwd)):
            raise ValueError("path outside workspace: " + rel)
        return full

    try:
        i = 0
        while i < len(body):
            l = body[i]
            if l.startswith("*** Add File: "):
                f, i, new = path(l[14:].strip()), i + 1, []
                while i < len(body) and not body[i].startswith("*** "):
                    new.append(body[i][1:] if body[i].startswith("+") else body[i])
                    i += 1
                os.makedirs(os.path.dirname(f) or ".", exist_ok=True)
                open(f, "w", encoding="utf-8").write("\n".join(new) + "\n")
                done.append("A " + l[14:].strip())
            elif l.startswith("*** Delete File: "):
                os.remove(path(l[17:].strip()))
                done.append("D " + l[17:].strip())
                i += 1
            elif l.startswith("*** Update File: "):
                rel, i = l[17:].strip(), i + 1
                f = path(rel)
                dest = f
                if i < len(body) and body[i].startswith("*** Move to: "):
                    dest, i = path(body[i][13:].strip()), i + 1
                src = open(f, encoding="utf-8").read().splitlines()
                cur, hunks = 0, []
                while i < len(body) and not body[i].startswith(("*** Add File", "*** Delete File", "*** Update File", "*** End Patch")):
                    if body[i].startswith("@@"):
                        hunks.append([body[i][2:].strip(), []])
                    elif body[i].strip() != "*** End of File":
                        if not hunks:
                            hunks.append(["", []])
                        hunks[-1][1].append(body[i])
                    i += 1
                for ctx_line, hl in hunks:
                    if ctx_line:
                        j = next((k for k in range(cur, len(src)) if src[k].strip() == ctx_line.strip()), None)
                        if j is not None:
                            cur = j + 1
                    old = [x[1:] if x[:1] in (" ", "-") else x for x in hl if not x.startswith("+")]
                    new = [x[1:] if x[:1] in (" ", "+") else x for x in hl if not x.startswith("-")]
                    pos = _find(src, old, cur)
                    if pos is None:
                        raise ValueError("Failed to find expected lines in %s:\n%s" % (rel, "\n".join(old)))
                    src[pos:pos + len(old)] = new
                    cur = pos + len(new)
                if dest != f:
                    os.remove(f)
                open(dest, "w", encoding="utf-8").write("\n".join(src) + "\n")
                done.append("M " + rel)
            elif l.strip():
                raise ValueError("Unexpected line in patch: " + l)
            else:
                i += 1
    except (OSError, ValueError) as e:
        return False, str(e)
    return True, "Success. Updated the following files:\n" + "\n".join(done)


def _find(src, old, start):
    if not old:
        return len(src)
    for norm in (lambda s: s, str.rstrip, str.strip):
        o = [norm(x) for x in old]
        for k in list(range(start, len(src) - len(old) + 1)) + list(range(0, start)):
            if [norm(x) for x in src[k:k + len(old)]] == o:
                return k
    return None


_HEREDOC = re.compile(r"^\s*(?:cd\s+(\S+)\s*&&\s*)?apply_patch\s*<<-?\s*['\"]?(\w+)['\"]?\s*\n(.*)\n\s*\2\s*$", re.S)


def patch_of(cmd):
    """(patch, subdir) if this shell call is an apply_patch invocation, else None."""
    if len(cmd) == 2 and cmd[0] in ("apply_patch", "applypatch"):
        return cmd[1], None
    if len(cmd) == 3 and cmd[0] in ("bash", "sh", "zsh") and cmd[1] in ("-lc", "-c"):
        m = _HEREDOC.match(cmd[2])
        if m:
            return m.group(3), m.group(1)
    return None


# ---------- tool execution ----------
def truncate(s, limit=10000):
    return s if len(s) <= limit else s[: limit // 2] + "\n[... %d characters truncated ...]\n" % (len(s) - limit) + s[-limit // 2:]


def exec_tool(name, args, ws, st):
    st["tool_calls"] += 1
    if isinstance(args, str):
        try:
            args = json.loads(args or "{}")
        except ValueError as e:
            st["malformed"] += 1
            return "failed to parse function arguments: %s" % e
    if name == "update_plan":
        return "Plan updated"
    if name != "shell" or not isinstance(args, dict):
        st["malformed"] += 1
        return "unsupported call: %s" % name
    cmd = args.get("command")
    if not isinstance(cmd, list) or not cmd or not all(isinstance(c, str) for c in cmd):
        st["malformed"] += 1
        return "failed to parse function arguments: command must be an array of strings"
    wd = os.path.normpath(os.path.join(ws, args.get("workdir") or "."))
    if not wd.startswith(ws) or not os.path.isdir(wd):
        wd = ws
    t0 = time.time()
    pt = patch_of(cmd)
    if pt is not None:
        ok, out = apply_patch(pt[0], os.path.join(wd, pt[1]) if pt[1] else wd)
        code = 0 if ok else 1
    else:
        env = dict(PYENV_ENV, PATH=os.path.dirname(PY) + os.pathsep + os.environ.get("PATH", ""), HOME=os.path.join(ws, ".home"),
                   MPLBACKEND="Agg", PYTHONDONTWRITEBYTECODE="1", LANG="C.UTF-8", LC_ALL="C.UTF-8")
        os.makedirs(env["HOME"], exist_ok=True)
        timeout = min(float(args.get("timeout_ms") or 60000), 300000) / 1000
        try:
            p = subprocess.Popen(cmd, cwd=wd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 start_new_session=True)
            try:
                out, code = p.communicate(timeout=timeout)[0].decode("utf-8", "replace"), p.returncode
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                out, code = p.communicate()[0].decode("utf-8", "replace") + "\ncommand timed out", 124
        except OSError as e:
            out, code = "execution error: %s" % e, 127
    if code != 0:
        st["cmd_errors"] += 1
    return json.dumps({"output": truncate(out), "metadata": {"exit_code": code, "duration_seconds": round(time.time() - t0, 1)}},
                      ensure_ascii=False)


# ---------- the loop ----------
def loop(ctx, mode, prompt, ws):
    st = {"turns": 0, "tool_calls": 0, "malformed": 0, "cmd_errors": 0, "tokens": 0, "api_error": None, "turn_cap": False, "final": ""}
    instr = open(os.path.join(ROOT, "agent", "codex_prompt.md"), encoding="utf-8").read()
    dev = skills_text() + "\n" + ENV_NOTE
    trace = []
    if mode == "responses":
        inp = [umsg(dev, "developer"), umsg(env_context(ws)), umsg(prompt)]
    else:
        inp = [{"role": "system", "content": instr + "\n\n" + dev}, {"role": "user", "content": env_context(ws) + "\n\n" + prompt}]
    for _ in range(MAX_TURNS):
        st["turns"] += 1
        try:
            if mode == "responses":
                r = ctx.client.responses({"instructions": instr, "input": inp, "tools": [SHELL, PLAN], "tool_choice": "auto",
                                          "parallel_tool_calls": False, "store": False, "max_output_tokens": ctx.max_tokens},
                                         stream=True)["response"]
                out = r.get("output") or []
                st["tokens"] += (r.get("usage") or {}).get("total_tokens") or 0
                inp += out
                calls = [(c.get("name"), c.get("arguments"), c.get("call_id")) for c in out if c.get("type") == "function_call"]
                text = output_text(r)
            else:
                r = ctx.client.chat(inp, tools=[chat_tool(SHELL), chat_tool(PLAN)], max_tokens=ctx.max_tokens)
                st["tokens"] += r["usage"].get("total_tokens") or 0
                inp.append({"role": "assistant", "content": r["text"] or None, **({"tool_calls": r["tool_calls"]} if r["tool_calls"] else {})})
                calls = [((c.get("function") or {}).get("name"), (c.get("function") or {}).get("arguments"), c.get("id")) for c in r["tool_calls"]]
                text = r["text"]
        except APIError as e:
            st["api_error"] = str(e)[:300]
            break
        trace.append({"text": text, "calls": [{"name": n, "arguments": a} for n, a, _ in calls]})
        if not calls:
            st["final"] = text[:1000]
            break
        for name, args, cid in calls:
            res = exec_tool(name, args, ws, st)
            trace[-1].setdefault("results", []).append(res[:2000])
            if mode == "responses":
                inp.append({"type": "function_call_output", "call_id": cid, "output": res})
            else:
                inp.append({"role": "tool", "tool_call_id": cid, "content": res})
    else:
        st["turn_cap"] = True
    return st, trace


# ---------- conformance ----------
def probes(c, mt):
    """Responses API checks Codex depends on. Yields (id, ok, note, codex_needs)."""
    q = "What's the weather in Paris? Use the tool."
    r1 = {}

    def basic():
        r1["r"] = c.responses({"input": "Say hello in one word.", "max_output_tokens": mt})
        return bool(output_text(r1["r"])), output_text(r1["r"])[:80]

    def instructions():
        t = output_text(c.responses({"instructions": "Always reply with exactly the word PINEAPPLE.", "input": [umsg("Hi there")],
                                     "max_output_tokens": mt}))
        return "pineapple" in t.lower(), t[:80]

    def developer():
        t = output_text(c.responses({"input": [umsg("The secret word is MANGO.", "developer"), umsg("What is the secret word? One word.")],
                                     "max_output_tokens": mt}))
        return "mango" in t.lower(), t[:80]

    def stream():
        ev = c.responses({"input": "Say hello in one word.", "max_output_tokens": mt}, stream=True)["events"]
        need = ["response.output_text.delta", "response.completed"]
        miss = [e for e in need if e not in ev]
        return not miss, "missing events %s" % miss if miss else "%d events" % len(ev)

    fc = {}

    def function_call():
        r = c.responses({"input": [umsg(q)], "tools": [WEATHER], "tool_choice": "auto", "max_output_tokens": mt})
        calls = [i for i in r.get("output") or [] if i.get("type") == "function_call"]
        if not calls:
            return False, "no function_call item; output types %s" % [i.get("type") for i in r.get("output") or []]
        fc["out"], cl = r["output"], calls[0]
        args = json.loads(cl.get("arguments") or "{}")
        return cl.get("name") == "get_weather" and "paris" in str(args.get("city", "")).lower() and bool(cl.get("call_id")), str(cl)[:120]

    def tool_result_roundtrip():
        if "out" not in fc:
            return False, "skipped: no function_call"
        cid = next(i["call_id"] for i in fc["out"] if i.get("type") == "function_call")
        t = output_text(c.responses({"input": [umsg(q)] + fc["out"] + [{"type": "function_call_output", "call_id": cid,
                                                                         "output": '{"temp_c": 23, "sky": "sunny"}'}],
                                     "tools": [WEATHER], "max_output_tokens": mt}))
        return "23" in t, t[:80]

    def stream_tool_call():
        r = c.responses({"input": [umsg(q)], "tools": [WEATHER], "tool_choice": "auto", "max_output_tokens": mt}, stream=True)["response"]
        ok = any(i.get("type") == "function_call" for i in r.get("output") or [])
        return ok, "" if ok else "no function_call in streamed output"

    def replay_store_false():
        if "r" not in r1:
            return False, "skipped: basic failed"
        out = r1["r"].get("output") or []
        t = output_text(c.responses({"input": [umsg("Say hello in one word.")] + out + [umsg("Now say goodbye in one word.")],
                                     "store": False, "max_output_tokens": mt}))
        kinds = sorted(set(i.get("type") for i in out))
        return bool(t), "replayed %s -> %s" % (kinds, t[:60])

    def parallel_calls():
        r = c.responses({"input": [umsg("What's the weather in Paris and in Rome? Use the tool for each.")], "tools": [WEATHER],
                         "parallel_tool_calls": True, "max_output_tokens": mt})
        n = sum(1 for i in r.get("output") or [] if i.get("type") == "function_call")
        return n >= 2, "%d calls" % n

    for name, fn, needed in (("basic", basic, True), ("instructions", instructions, True), ("developer_message", developer, True),
                             ("stream_events", stream, True), ("function_call", function_call, True),
                             ("tool_result_roundtrip", tool_result_roundtrip, True), ("stream_tool_call", stream_tool_call, True),
                             ("replay_store_false", replay_store_false, True), ("parallel_tool_calls", parallel_calls, False)):
        try:
            ok, note = fn()
        except AccountError:
            raise
        except APIError as e:
            ok, note = False, str(e)[:300]
        except Exception as e:
            ok, note = False, "%s: %s" % (type(e).__name__, str(e)[:200])
        yield name, ok, note, needed


def run(ctx):
    S, st = "agent", ctx.store
    if not st.get(S, "api:parallel_tool_calls"):  # last probe: present means all were stored
        for name, ok, note, needed in probes(ctx.client, ctx.max_tokens):
            st.add(S, "api:" + name, {"ok": ok, "note": note, "codex_needs": needed})
            ctx.log(S, "responses api %s: %s" % (name, "ok" if ok else "FAIL " + note[:120]))
    api = [i for i in list(st.items.values()) if i["suite"] == S and i["id"].startswith("api:")]  # other suites write concurrently
    ready = all(i["ok"] for i in api if i["codex_needs"])
    mode = "responses" if ready else "chat"
    if not ready:
        ctx.log(S, "endpoint is not Codex-ready; running agent tasks over chat completions instead")
    ensure_pyenv()
    tasks = json.loads(subprocess.run([PY, TASKS, "list"], capture_output=True, text=True, check=True, env=PYENV_ENV).stdout)
    if ctx.quick:
        tasks = [t for t in tasks if t["quick"]]

    def one(t):
        ws = os.path.join(os.path.abspath(ctx.out), "agent", t["id"])
        shutil.rmtree(ws, ignore_errors=True)
        os.makedirs(ws)
        subprocess.run([PY, TASKS, "setup", t["id"], ws], check=True, env=PYENV_ENV)
        t0 = time.time()
        s, trace = loop(ctx, mode, t["prompt"], ws)
        chk = subprocess.run([PY, TASKS, "check", t["id"], ws], capture_output=True, text=True, env=PYENV_ENV)
        try:
            res = json.loads(chk.stdout)
        except ValueError:
            res = {"pass": False, "detail": "checker crashed: " + chk.stderr[-200:]}
        with open(os.path.join(ws, "transcript.json"), "w", encoding="utf-8") as f:
            json.dump(trace, f, indent=1, ensure_ascii=False)
        fail = ("pass" if res["pass"] else "api_error" if s["api_error"] else "turn_cap" if s["turn_cap"] else
                "no_action" if not s["tool_calls"] else "malformed_calls" if s["malformed"] * 2 >= s["tool_calls"] else "wrong_result")
        return dict(s, ok=res["pass"], detail=res["detail"], cat=t["cat"], lang=t["lang"], mode=mode, wall=round(time.time() - t0, 1),
                    outcome=fail)
    ctx.map(S, [("task:" + t["id"], t) for t in tasks], one, workers=ctx.args.agent_workers)


def summarize(items, meta):
    api = [i for i in items if i["id"].startswith("api:")]
    tasks = [i for i in items if i["id"].startswith("task:")]
    rows, md = [], []
    if api:
        bad = [i["id"][4:] for i in api if i["codex_needs"] and not i["ok"]]
        rows.append(("agent.codex_ready", "Codex-ready (Responses API)", "yes" if not bad else "NO (fails: %s)" % ", ".join(bad), 0 if bad else 1))
        md += ["Responses API conformance (what Codex CLI needs):", "", "| check | result | note |", "|---|---|---|"]
        md += ["| %s%s | %s | %s |" % (i["id"][4:], "" if i["codex_needs"] else " (optional)", "ok" if i["ok"] else "FAIL",
                                      i["note"].replace("|", "/").replace("\n", " ")[:160]) for i in api]
        md.append("")
    if tasks:
        def frac(g):
            return "%d/%d" % (sum(1 for i in g if i["ok"]), len(g))
        parts = ["%s %s" % (c, frac([i for i in tasks if i["cat"] == c])) for c in ("excel", "powerpoint", "code") if any(i["cat"] == c for i in tasks)]
        parts.append("Persian %s" % frac([i for i in tasks if i["lang"] == "fa"]))
        rows.append(("agent.tasks", "Agent tasks, Codex-style (%s)" % tasks[0]["mode"], "%s (%s)" % (frac(tasks), ", ".join(parts)),
                     sum(1 for i in tasks if i["ok"]) / len(tasks)))
        calls = sum(i["tool_calls"] for i in tasks)
        rows.append(("agent.malformed", "Malformed agent tool calls", "%d of %d" % (sum(i["malformed"] for i in tasks), calls),
                     sum(i["malformed"] for i in tasks) / max(1, calls)))
        tok = statistics.median(i["tokens"] for i in tasks)
        rows.append(("agent.tokens", "Agent tokens per task (median)", "%d" % tok, tok))
        if tasks[0]["mode"] != "responses":
            md.append("**Tasks ran over chat completions because the Responses API checks failed: Codex CLI cannot use this endpoint as served.**\n")
        md += ["| task | lang | result | turns | tool calls | malformed | failed cmds | tokens | seconds | detail |",
               "|---|---|---|---|---|---|---|---|---|---|"]
        md += ["| %s | %s | %s | %d | %d | %d | %d | %d | %s | %s |" % (
            i["id"][5:], i["lang"], i["outcome"], i["turns"], i["tool_calls"], i["malformed"], i["cmd_errors"], i["tokens"], i["wall"],
            (i.get("api_error") or i["detail"] or "").replace("|", "/").replace("\n", " ")[:150]) for i in sorted(tasks, key=lambda i: i["id"])]
        md.append("\nProduced files and full transcripts: `agent/<task>/` in this run's directory.")
    return rows, "\n".join(md)
