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
make run URL=http://localhost:8000/v1 LABEL=qwen-awq        # full run, ~45 min
```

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
| `perf` | Avg time to first token, decode tok/s, prefill speed (1k–32k prompts), and **max concurrent users**: a sweep over 1, 2, 4, … 256 users finds the most that still get p95 TTFT ≤ `--sla-ttft` (2 s) and ≥ `--sla-tps` (10 tok/s) each |
| `chat` | Which mixed-role histories the server accepts (multiple or mid-conversation system messages, consecutive turns, `developer` role, content parts, tool messages…), and whether the model then answers correctly. Also: recall across 20 turns, persona, latest instruction wins |
| `json` | `response_format` json_schema / json_object support and validity, and JSON from prompting alone (EN + FA values) |
| `tools` | Function calling: tool choice, argument types and enums, arrays, parallel calls, staying quiet when no tool fits, `tool_choice`, using tool results, Persian requests |
| `persian` | 15 Persian prompts checked for script purity, Arabic ي/ك, leaked Chinese/Cyrillic, and repetition loops. **Full answers go in the report for you to judge fluency.** Also: Persian token cost vs English |
| `rag` | Fictional knowledge base (EN + FA): answer in 1 of 5 / 1 of 20 chunks, multi-hop, conflicting versions, citations, and the **hallucination rate** when the answer isn't there |
| `longctx` | Find one record among thousands of near-identical ones, at 1k to 128k tokens and 5 depths. Gives the **effective context**. Detects silent truncation |
| `evals` | MMLU-Pro (420), GSM8K (250), Global-MMLU English vs Persian (the same 300 questions), each with a 95% confidence interval |
| `agent` | (1) **Codex-ready?** Checks that `/v1/responses` covers what Codex CLI needs (streaming, function calls, tool results, `store:false` replay, developer messages). (2) An emulated Codex loop runs 17 tasks: Excel (aggregate, formulas, cleaning, lookups, charts, formats, Persian/RTL), PowerPoint (outline, edit, build a deck with a chart, notes, Persian deck, reorder/delete), and code (fix failing tests, write a script) |

### Execution order and concurrency
- `perf` runs first and alone, so its timings are clean.
- Every other suite then runs in parallel. They share one cap on in-flight requests (`--workers`, default 32).
- Agent tasks run 8 at a time (`--agent-workers`).

### Comparing quantizations
- Read the ±CI next to each eval score. Two quantizations whose intervals overlap aren't meaningfully different on that test.
- The full run uses bigger samples, so its intervals are tighter.

## Options

```
--suites perf,rag,...   subset of suites (default all)
--quick                 small samples
--model NAME            if the server hosts several models (default: auto)
--api-key KEY           or env OPENAI_API_KEY
--max-context N         override detected context length
--max-tokens N          generation cap for quality tests (default 4096; thinking models need room)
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
