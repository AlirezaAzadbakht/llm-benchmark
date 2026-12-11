# llm-benchmark

Point it at an OpenAI-compatible endpoint (vLLM, llama.cpp, Ollama, …) and get one report that answers:
- how fast it is
- how many users it can serve
- how good its Persian is
- whether it handles long context, RAG, tool calls and mixed-role chats
- how smart it is
- whether it works as a **Codex-style agent on Excel/PowerPoint files**

Run it once per quantization and compare them side by side.

**Nothing to install.** The harness is plain `python3` (3.8+, stdlib only). Datasets and a portable Python for the agent tests (x86_64, with openpyxl, pandas, python-pptx, XlsxWriter and matplotlib) are committed to the repo. The box needs no internet.

## Quick start

```bash
git clone https://github.com/AlirezaAzadbakht/llm-benchmark && cd llm-benchmark
```

```bash
make quick URL=http://localhost:8000/v1 LABEL=qwen-awq      # ~10 min smoke run
```

```bash
make run URL=http://localhost:8000/v1 LABEL=qwen-awq        # full run: hours for reasoning models
```

A full run of a reasoning model takes hours on a GPU server, and can take days when the model is offloaded to CPU (KTransformers, llama.cpp with offload). It resumes, so stop and restart it whenever you need to.

```bash
make compare RUNS="results/qwen-bf16 results/qwen-awq results/qwen-q4km"
```

Without `make`:

```bash
python3 bench.py run --url http://localhost:8000/v1 --label qwen-awq [--quick]
```

Results land in `results/<label>/`:

| file | contents |
|---|---|
| `report.md` | the scorecard, per-suite details, and full Persian answers to read yourself |
| `results.json` | the scorecard as data |
| `items.jsonl` | every test case: raw replies, timings, errors |
| `agent/<task>/` | the files the agent produced (open the xlsx/pptx) and its full transcript |

**Interrupted?** Run the same command again. Finished cases are skipped. Delete the results directory to start over.

## Keeping results on GitHub

```bash
make push
```

This commits everything under `results/` and pushes it to `main`. Each run has its own folder, so several boxes can push without conflicts. The repo is public: the results include the endpoint URL from `meta.json`. API keys are never saved, and `make push` refuses to push if the key it was given (`API_KEY=` or `OPENAI_API_KEY`) appears in `results/`.

**No GitHub login needed on the boxes.** The repo carries its own push key in `.deploy/`. It is a *deploy key*, which can push to this one repo only, and it is protected by a passphrase. On any box, `make push` asks for that passphrase once and pushes. Use `make push KEY=` to push with your own git login instead.

Set it up once, on your own machine:

```bash
make deploy-key
```

1. Pick a long passphrase, such as 5 or more random words. The key file is public, so anyone can download it and try to guess the passphrase offline.
2. If the `gh` CLI is logged in, the key is registered on GitHub automatically. If not, the command prints the key: add it under the repo's **Settings → Deploy keys → Add deploy key**, and tick **Allow write access**.
3. Commit and push the key, then `git pull` it on the boxes:

   ```bash
   git commit -m "add push key" && git push
   ```

Anyone who knows the passphrase can push to `main`, and that includes code your boxes will run, so share it only with people you trust. To revoke the key, delete it under **Deploy keys**.

If the box blocks port 22, add this to `~/.ssh/config` so SSH goes over port 443:

```
Host github.com
  Hostname ssh.github.com
  Port 443
```

If the box can't reach GitHub at all, copy the run back with `scp -r box:llm-benchmark/results/<label> results/`, then run `make push` on a machine that can.

## What it measures

| suite | question it answers |
|---|---|
| `perf` | Avg time to first token, decode tok/s, prefill speed (1k–32k prompts), and **max concurrent users**: sweeps over 1, 2, 4, … 256 users find the most that still get p95 TTFT ≤ `--sla-ttft` (2 s) and ≥ `--sla-tps` (10 tok/s) each. There are three sweeps:<br>• **chat**: 1k-token prompts<br>• **mixed**: 70% chat, 20% 8k RAG, 10% 32k documents. Also reports the **longest pause mid-reply**, which shows when someone else's long prompt freezes your stream<br>• **shared**: every user shares one 4k system prompt, which shows whether prefix caching works<br>Then an **overload** test runs 2× the users the chat sweep could serve, back to back with mixed traffic, for 3 minutes. It reports errors, p95 TTFT, pauses, whether throughput drops as the load goes on, whether answers with a known result stay right under load (vs. the server idle), and whether the server serves a new user right afterwards |
| `chat` | Which mixed-role histories the server accepts (multiple or mid-conversation system messages, consecutive turns, `developer` role, content parts, tool messages…), and whether the model then answers correctly. Also: recall across 20 turns, persona, latest instruction wins |
| `json` | `response_format` json_schema / json_object support and validity, and JSON from prompting alone (EN + FA values) |
| `tools` | Function calling among 28 tools, 20 of them near-miss decoys: tool choice, argument types and enums, nested objects and arrays, up to 4 parallel calls, string arguments with quotes, newlines, JSON and Persian (these break weak tool-call parsers), staying quiet when no tool fits, `tool_choice`, using tool results, referring back 8 turns, Persian requests |
| `persian` | 15 open Persian prompts checked for script purity, Arabic ي/ك, leaked Chinese/Cyrillic, and repetition loops. **Full answers go in the report for you to judge fluency.** Plus 10 manager-style prompts (briefing, decision memo, KPI table, board minutes…), each with 3–5 constraints checked by code: item counts, word limits, required words, Persian digits only, no Latin letters. Also: Persian token cost vs English |
| `rag` | Fictional knowledge base (EN + FA): answer in 1 of 5 / 20 / 100 chunks, multi-hop, conflicting versions, "which product has the longest warranty" over 40 chunks, citations, and the **hallucination rate** on three traps: the product isn't there, the product is there but the fact asked for isn't, and a near-identical name ("Router 41" when only "Router 14" exists) |
| `analysis` | Business analysis for managers (EN + FA): a 288-row sales table (24 months × 4 regions × 3 products) in the prompt, with exact questions (YoY growth, which region drove the Q3 drop, margin, months below target, revenue share, best month) and a 5-bullet CEO briefing that must name the planted problem and **must not invent percentages** |
| `longctx` | Find one record among thousands of near-identical ones, from 1k up to 1M tokens (as far as the server allows) and 5 depths. Gives the **effective context**. Also, at every length, list and count 4–7 records scattered through the context (**aggregation**, which separates models long after single-needle recall is perfect). Detects silent truncation |
| `evals` | MMLU-Pro (420), SuperGPQA hard (400 graduate-level questions with 10 options), Global-MMLU English vs Persian (the same 300 questions), each with a 95% confidence interval and the number of replies cut at max_tokens |
| `agent` | (1) **Codex-ready?** Checks that `/v1/responses` covers what Codex CLI needs (streaming, function calls, tool results, `store:false` replay, developer messages). (2) An emulated Codex loop runs 21 tasks: Excel (aggregate, formulas, cleaning, lookups, charts, formats, Persian/RTL, reconcile bank vs ledger, monthly pivot with growth), PowerPoint (outline, edit, build a deck with a chart, notes, Persian deck, reorder/delete, Persian executive deck from data), and code (fix failing tests, write a script, fix 3 bugs across a package). Also reports median tokens per task |
| `reasoning` | **Reasoning effort.** Sends each `reasoning_effort` (not sent, none, minimal, low, medium, high, xhigh) on a short puzzle and on a streamed call with one tool, the shape the apps use. Reports which values the server accepts and whether the effort changes how much the model thinks (reasoning tokens, or completion tokens when none are reported). The app suites use it to choose their efforts |
| `bi_agent` | **App fit: Persian BI agent.** It writes SQL against an obscure schema (cryptic names, status codes, Jalali dates stored as text, rial amounts, no foreign keys); the tools really run on a seeded SQLite database. Checks: correct join totals, a `[[run:id]]` after every number, using learned code meanings, `clarify` for a vague question, refusing writes, proposing (not running) a full export, recovering from an SQL error, no "trillion", plus one-shot SQL repair, a grounded KPI digest and suggestion JSON |
| `docs_agent` | **App fit: Persian document assistant.** Answers only from a small corpus and cites every claim `[[K…]]`. Checks: current version over a superseded one, abstaining without claiming something "doesn't exist", naming a conflict and settling it by a stated precedence rule, asking which product version, typos and colloquial Persian, an English source answered in Persian, ignoring instructions planted in a document, plus JSON helpers (rerank, claim-by-claim verification, query rewrite, exhaustive listing, structured notes) |
| `tax_law` | **App fit: public tax-law assistant.** Searches a fictional law corpus and links every article with the exact URL a tool returned. Checks: amended text over a void one, an honest "not found" with no invented article or link, no tools for a greeting, a circular looked up by number, a Jalali deadline (31/30/29-day months), tax and social-security searched separately, an injected passage ignored, plus a grounded one-shot answer and a draft-return review with fixed headings |
| `tax_case` | **App fit: company tax-case agent.** Works over one company's ledger, draft return and case file. Checks: sums taken from the aggregation tool (not mental math), taxable income and tax payable not confused with pre-tax profit, no technical field names, another company's data and tax evasion refused, citations only from the regulations tool (none invented when it finds nothing or is down), plus JSON helpers (return review with signed tax effects, document extraction, notice date, journal column mapping) and a financial-statement note that must not compute new numbers |

### App fit verdicts
The four app suites mimic real products' LLM contracts: a paraphrased Persian system prompt, a realistic tool catalog (near-miss decoys included), fictional data, and the product's loop shape. That shape is streamed tool calls, an injected per-round budget note, and a forced final round (no tools, or `tool_choice: "none"`). Each suite ends in one scorecard row:
- **READY**: every critical case passes, and at least 80% of all cases pass.
- **RISKY**: every critical case passes, but fewer than 80% of all cases do.
- **NOT READY**: a critical case fails, or the detected context window is under 32k.

**Reasoning effort.** The app suites run every case at each effort `--efforts` names. With the default, `auto`, they run once with no `reasoning_effort` sent, then again at each of none, low, medium and high that the server accepts with and without tools. A model that ignores the knob (same tokens at every effort) runs once. The scorecard shows one verdict per effort plus **best effort**: the READY effort with the fewest tokens per case. Ids are `case` at the default and `case@effort` otherwise, so older results still resume, and `compare` pairs each effort across runs.
- **A server refusing an effort:** the case is marked rejected, not failed, and is not scored. An effort it refuses on every case reads `rejected by server`.
- **The default refused** (an HTTP 400 about reasoning, typically tools combined with reasoning): the case retries with `none`, as the products do, and the report counts those fallbacks.
- **`--extra-body`:** per-effort runs override any `reasoning_effort` set there.
- **Other choices:** `--efforts default` gives a single run as before; `--efforts none,high` picks efforts.

A critical case is one whose failure the user would see as a broken product: a made-up number or citation, a write that wasn't refused, leaked data, invalid helper JSON. `--quick` runs only the critical cases. The products send no `max_tokens`, so these suites allow at least 16k output tokens whatever `--max-tokens` says: a reasoning model is not failed for a budget the product never sets.

### Execution order and concurrency
- `perf` runs first and alone, so its timings are clean.
- Every other suite then runs in parallel. They share one cap on in-flight requests (`--workers`, default 32).
- Agent tasks run 8 at a time (`--agent-workers`).

### Comparing models and quantizations
- `compare` ends with **"Can these runs be told apart?"**: one line per suite (and per eval set) on the items every run answered.
  - Runs are ranked by accuracy on those shared items.
  - Neighbours are compared item by item with an exact McNemar test: `>` (p < 0.05) is a real difference, `≈` is not.
  - This is far more sensitive than checking whether ±CIs overlap, because every run answers the same questions.
- **all pass** is the share of items every run got right. When it is near 100%, that suite is too easy to rank those models.
- A quick run and a full run compare on the items they share, so a slow box can run `--quick` and still be ranked, with less certainty.
- An eval score followed by "N cut" lost N answers to the token cap. Raise `--max-tokens` before reading it as a weaker model.

## Options

```
--suites perf,rag,...   subset of suites (default all)
--quick                 small samples
--model NAME            if the server hosts several models (default: auto)
--api-key KEY           or env OPENAI_API_KEY
--max-context N         override detected context length (longctx stops at 128k when the server doesn't report one)
--max-tokens N          generation cap for quality tests (default 32768: reasoning models think for a long time)
--extra-body JSON       merged into every chat request, e.g. '{"chat_template_kwargs":{"enable_thinking":false}}'
--sla-ttft S --sla-tps N   what "a user is served well" means for the concurrency sweep
--max-users N           concurrency sweep ceiling (default 256)
```

With make, pass these through `ARGS`:

```bash
make run URL=... ARGS="--sla-ttft 3 --max-users 128"
```

## Server tips

- **vLLM:**
  - Tool calls need `--enable-auto-tool-choice --tool-call-parser <hermes|llama3_json|mistral|…>`.
  - Codex needs a vLLM version with the Responses API.
- **llama.cpp:** tool calls and proper chat templates need `--jinja`. Set `-c` to the context you want tested.
- **Comparing several models:** run each one in the same mode (for example thinking on, with its recommended sampling via `--extra-body`) and put the mode in `LABEL`. Otherwise you compare settings, not models.
- **Ollama:** the default context is small, and it **silently truncates** longer prompts. The report warns when that happens. Raise it with `OLLAMA_CONTEXT_LENGTH`.

## Agent suite notes

- It emulates what Codex CLI sends a third-party model:
  - Codex's default instructions (`agent/codex_prompt.md`)
  - the `shell` tool, with `apply_patch` invoked through it
  - `update_plan`
  - the bundled OpenAI `spreadsheet` skill
  - an environment-context message, over `/v1/responses` with `store:false`
- If the endpoint fails the Responses checks, the tasks run over chat completions instead, so you still learn what the model can do. The report then says Codex can't use the endpoint as served.
- **The model's shell commands really run on the box.** They run in a throwaway directory with timeouts, but there is no sandbox, so run the benchmark as an unprivileged user.
- The portable Python unpacks to `.cache/pyenv` on first use (~270 MB on disk).
- **Adding a task:** each one is a prompt plus three functions (setup, check, reference solve) in `agent/tasks.py`. Check it with:

  ```bash
  .cache/pyenv/python/bin/python3 agent/tasks.py selftest
  ```

## Development

```bash
make test     # offline: mock OpenAI server, full --quick run, resume, compare
```

```bash
make vendor   # dev machine with internet: rebuild bundled Python, datasets, Codex prompt, skills
```

Sources and licenses of everything vendored are listed in [data/SOURCES.md](data/SOURCES.md).
