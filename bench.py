#!/usr/bin/env python3
"""LLM benchmark for OpenAI-compatible endpoints. Stdlib only (python3 >= 3.8).

  python3 bench.py run --url http://HOST:8000/v1 [--quick] [--suites perf,rag] [--label q4km]
  python3 bench.py report results/q4km
  python3 bench.py compare results/a results/b
"""
import argparse, json, os, random, re, sys, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

from llmbench import agent, analysis, bi_agent, chat, docs_agent, evals, longctx, perf, persian, rag, reasoning, report, synth, tax_case, tax_law, tools
from llmbench.client import APIError, Client

ROOT = os.path.dirname(os.path.abspath(__file__))
# name -> (run, summarize). perf always runs first and alone; the rest run in parallel.
SUITES = {
    "perf": (perf.run, perf.summarize),
    "chat": (chat.run_chat, chat.sum_chat),
    "json": (chat.run_json, chat.sum_json),
    "tools": (tools.run, tools.summarize),
    "persian": (persian.run, persian.summarize),
    "rag": (rag.run, rag.summarize),
    "analysis": (analysis.run, analysis.summarize),
    "longctx": (longctx.run, longctx.summarize),
    "evals": (evals.run, evals.summarize),
    "agent": (agent.run, agent.summarize),
    # which reasoning_effort values the server accepts, and whether they change anything; the app suites below use it
    "reasoning": (reasoning.run, reasoning.summarize),
    # app fit: one suite per product contract, each ending in READY / RISKY / NOT READY (per reasoning effort)
    "bi_agent": (bi_agent.run, bi_agent.summarize),
    "docs_agent": (docs_agent.run, docs_agent.summarize),
    "tax_law": (tax_law.run, tax_law.summarize),
    "tax_case": (tax_case.run, tax_case.summarize),
}


class Store:
    """Append-only items.jsonl: one line per finished case. Resume = skip ids already present."""

    def __init__(self, path, drop=()):
        self.path, self.lock, self.items = path, threading.Lock(), {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                text = f.read()
            for line in text.splitlines():
                try:
                    it = json.loads(line)
                    self.items[(it["suite"], it["id"])] = it
                except (ValueError, KeyError):
                    pass  # torn last line from a kill
            if any(s in drop for s, _ in self.items):  # --redo: forget these suites' cases
                self.items = {k: v for k, v in self.items.items() if k[0] not in drop}
                with open(path + ".tmp", "w", encoding="utf-8") as f:
                    f.writelines(json.dumps(v, ensure_ascii=False) + "\n" for v in self.items.values())
                os.replace(path + ".tmp", path)
            elif text and not text.endswith("\n"):
                with open(path, "a", encoding="utf-8") as f:
                    f.write("\n")  # so the next append doesn't glue onto the torn line

    def get(self, suite, id):
        return self.items.get((suite, id))

    def add(self, suite, id, data):
        it = dict(data, suite=suite, id=id)
        with self.lock:
            self.items[(suite, id)] = it
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
        return it


class Ctx:
    def __init__(self, args, client, perf_client, store, out, info):
        self.args, self.client, self.perf_client, self.store, self.out, self.info = args, client, perf_client, store, out, info
        self.quick, self.max_tokens = args.quick, args.max_tokens

    def log(self, suite, msg):
        print("%s [%s] %s" % (time.strftime("%H:%M:%S"), suite, msg), file=sys.stderr, flush=True)

    def map(self, suite, cases, fn, workers=None):
        """Run fn(arg) for each (id, arg) not yet stored, concurrently; store each result as it lands.
        An exception (network etc.) is logged and NOT stored, so a rerun retries that case."""
        todo = [(i, a) for i, a in cases if not self.store.get(suite, i)]
        if len(todo) < len(cases):
            self.log(suite, "resuming: %d/%d already done" % (len(cases) - len(todo), len(cases)))
        if not todo:
            return
        done, step = 0, max(1, len(todo) // 10)
        with ThreadPoolExecutor(workers or self.args.workers) as ex:
            futs = {ex.submit(fn, a): i for i, a in todo}
            for f in as_completed(futs):
                done += 1
                try:
                    self.store.add(suite, futs[f], f.result())
                except Exception as e:
                    self.log(suite, "case %s failed (will retry on resume): %s" % (futs[f], e))
                if done % step == 0 or done == len(todo):
                    self.log(suite, "%d/%d" % (done, len(todo)))


def probe(c, args):
    """Find the model, server kind, max context, and chars-per-token (EN/FA) for prompt sizing."""
    info = {"server": "unknown", "max_ctx": args.max_context}
    models = c.get("/models").get("data") or []
    info["models"] = [m.get("id") for m in models]
    if args.model == "auto":
        if not models:
            sys.exit("no models at %s/models; pass --model" % c.url)
        if len(models) > 1:
            print("several models served, using %s (pass --model to choose): %s" % (models[0]["id"], info["models"]), file=sys.stderr)
        c.model = models[0]["id"]
    m = next((x for x in models if x.get("id") == c.model), {})
    if m.get("max_model_len"):
        info["server"], info["max_ctx"] = "vllm", info["max_ctx"] or m["max_model_len"]
    else:
        for path, kind in (("/props", "llama.cpp"), ("/api/version", "ollama")):
            try:
                p = c.get(path, root=True)
            except Exception:
                continue
            info["server"] = kind
            if kind == "llama.cpp":
                n = (p.get("default_generation_settings") or {}).get("n_ctx") or p.get("n_ctx")
                info["max_ctx"] = info["max_ctx"] or n
            else:  # Ollama: the loaded model's runtime context (num_ctx), not its training length
                try:
                    ps = [x for x in c.get("/api/ps", root=True).get("models") or [] if x.get("name") == c.model or x.get("model") == c.model]
                    info["max_ctx"] = info["max_ctx"] or (ps[0].get("context_length") if ps else None)
                except Exception:
                    pass
            break
    # chars per token, measured from usage.prompt_tokens on equivalent EN / FA records. Ask for a one-word reply with
    # the full budget: some gateways answer HTTP 400 instead of finish_reason "length" when a reasoning model is cut off.
    def prompt_tokens(text):
        return c.chat([{"role": "user", "content": text + "\n\nReply with only: OK"}], max_tokens=args.max_tokens)["usage"].get("prompt_tokens")
    base = prompt_tokens("")
    info["cpt"], info["tokens_per_record"] = {"en": 4.0, "fa": 2.5}, {}
    for lang in ("en", "fa"):
        recs = synth.haystack(random.Random(7), lang, 4000)
        text = "\n".join(r["text"] for r in recs)
        pt = prompt_tokens(text)
        if base and pt and pt > base:
            info["cpt"][lang] = len(text) / (pt - base)
            info["tokens_per_record"][lang] = (pt - base) / len(recs)
    return info


def cmd_run(a):
    extra = json.loads(a.extra_body) if a.extra_body else None
    sem = threading.BoundedSemaphore(a.workers)
    c = Client(a.url, a.model, a.api_key, extra, sem=sem)
    try:
        info = probe(c, a)  # resolves --model auto
    except Exception as e:
        sys.exit("cannot talk to %s: %s" % (a.url, e))
    pc = Client(a.url, c.model, a.api_key, extra)  # perf: no shared cap, it controls its own concurrency
    label = a.label or re.sub(r"[^\w.-]+", "_", c.model.split("/")[-1])
    out = a.out or os.path.join(ROOT, "results", label + ("-quick" if a.quick else ""))
    os.makedirs(out, exist_ok=True)
    meta = {"url": a.url, "model": c.model, "label": label, "quick": a.quick, "info": info,
            "args": {k: v for k, v in vars(a).items() if k not in ("api_key", "func")}, "updated": time.strftime("%Y-%m-%d %H:%M:%S")}
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1, ensure_ascii=False)
    print("model=%s server=%s max_ctx=%s chars/token=%s -> %s" % (c.model, info["server"], info["max_ctx"],
          {k: round(v, 2) for k, v in info["cpt"].items()}, out), file=sys.stderr)

    names = list(SUITES) if a.suites == "all" else [s.strip() for s in a.suites.split(",")]
    bad = [n for n in names if n not in SUITES]
    if bad:
        sys.exit("unknown suites %s; choose from %s" % (bad, ",".join(SUITES)))
    ctx = Ctx(a, c, pc, Store(os.path.join(out, "items.jsonl"), drop=names if a.redo else ()), out, info)

    def safe(name):
        try:
            SUITES[name][0](ctx)
            ctx.log(name, "done")
        except Exception:
            ctx.log(name, "CRASHED (rerun resumes):\n" + traceback.format_exc())

    try:
        if "perf" in names:
            safe("perf")  # alone: other traffic would corrupt latency numbers
        threads = [threading.Thread(target=safe, args=(n,), daemon=True) for n in names if n != "perf"]
        for t in threads:
            t.start()
        for t in threads:
            while t.is_alive():
                t.join(1)
    except KeyboardInterrupt:
        print("\ninterrupted; rerun the same command to resume", file=sys.stderr)
        report.build(out, SUITES)
        os._exit(130)
    path = report.build(out, SUITES)
    print("report: " + path, file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")
    r = sub.add_parser("run", help="benchmark an endpoint")
    r.add_argument("--url", required=True, help="OpenAI-compatible base URL, e.g. http://localhost:8000/v1")
    r.add_argument("--model", default="auto")
    r.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY"))
    r.add_argument("--label", help="run name (default: model name); output goes to results/<label>")
    r.add_argument("--out", help="output dir (overrides --label)")
    r.add_argument("--suites", default="all", help="comma list of: " + ",".join(SUITES))
    r.add_argument("--quick", action="store_true", help="small samples (~10 min smoke run)")
    r.add_argument("--redo", action="store_true", help="re-run the chosen --suites from scratch (forgets their saved cases)")
    r.add_argument("--workers", type=int, default=32, help="max requests in flight across all suites")
    r.add_argument("--agent-workers", type=int, default=8, help="agent tasks run at once")
    r.add_argument("--max-context", type=int, help="override detected context length")
    r.add_argument("--max-tokens", type=int, default=32768, help="generation cap for quality tests (thinking models need room)")
    r.add_argument("--efforts", default="auto", help="reasoning efforts the app-fit suites run at: auto (default, not sent, "
                   "plus every accepted effort among %s that changes the model's thinking), default (not sent, one run), "
                   "or a comma list such as none,high" % ",".join(reasoning.AUTO))
    r.add_argument("--extra-body", help="JSON merged into every chat request, e.g. '{\"chat_template_kwargs\":{\"enable_thinking\":false}}'")
    r.add_argument("--sla-ttft", type=float, default=2.0, help="p95 TTFT seconds a user tolerates")
    r.add_argument("--sla-tps", type=float, default=10.0, help="median decode tok/s each user needs")
    r.add_argument("--max-users", type=int, default=256, help="concurrency sweep ceiling")
    r.set_defaults(func=cmd_run)
    rp = sub.add_parser("report", help="rebuild report.md from a run dir")
    rp.add_argument("dir")
    rp.set_defaults(func=lambda a: print(report.build(a.dir, SUITES)))
    cp = sub.add_parser("compare", help="side-by-side scorecards")
    cp.add_argument("dirs", nargs="+")
    cp.set_defaults(func=lambda a: print(report.compare(a.dirs, SUITES)))
    a = p.parse_args()
    if not getattr(a, "func", None):
        p.print_help()
        sys.exit(2)
    a.func(a)


if __name__ == "__main__":
    main()
