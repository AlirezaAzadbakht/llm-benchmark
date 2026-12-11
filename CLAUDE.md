# CLAUDE.md

Stdlib-only Python benchmark for OpenAI-compatible endpoints. `bench.py run` writes one folder per run under `results/<label>/`; `python3 test_bench.py` must end with `ALL OK` after any code change. This repo is **public**: never write API keys, private data, or the names of the products the app-fit suites model. Call those suites `bi_agent`, `docs_agent`, `tax_law`, `tax_case`.

## Running
- Full run, resumable (rerun the same command after an interruption): `make run URL=http://HOST:PORT/v1 MODEL=<id> LABEL=<label> ARGS="--max-tokens 4096"`.
- `make suite SUITES=a,b` runs only those suites; `ARGS="--redo"` re-runs them from scratch; `make quick` runs criticals only and writes to `results/<label>-quick`.
- `make push` commits `results/` as `results: <dirs>` and pushes.
- Keep `--max-tokens` and `--extra-body` the same as the folder's earlier runs (`meta.json` → `args`). Otherwise one folder mixes budgets.

## Analysing or comparing results

When asked to analyse a run or compare models, work out *why* the numbers differ and whether the difference is real. Do not just restate the scorecard.

### 1. Load the data
- **`results/<label>/meta.json`:** model, url, `info.max_ctx`, and `args` (`max_tokens`, `extra_body`, `efforts`, `quick`). These are the args of the **latest** invocation only.
- **`items.jsonl`:** one JSON line per finished case, keyed by `(suite, id)`; a later line with the same key wins.
  - Useful fields: `ok`/`score`, `cut`, `set`, `missed`, `text`/`reply`, `calls`, `error`, `effort`, `rejected`, `fallback`, `tokens`, `request_seconds`.
- **`results.json`:** scorecard rows `{key, label, value, num}`.
- **`report.md`:** per-suite tables and every app-suite answer.
- **`python3 bench.py compare results/a results/b …`:** rebuilds each report and prints the side-by-side scorecard. Its **"Can these runs be told apart?"** section is the paired test: exact McNemar on the items every run answered, per suite, per eval set, and per reasoning effort (`<suite>.effort=<e>`). It writes `compare.md` (gitignored).
- **`-quick` folders** are smoke runs (critical app cases only, small samples). Never rank them against a full run.

### 2. Check the runs are comparable before ranking
- **Same settings:** same `max_tokens`, `extra_body` and gateway. A resumed folder can mix budgets; if `meta.json` cannot tell you, say so.
- **Coverage:** count items per suite in each run. A case that hit a transport or account error (HTTP 402, a dropped connection) is **not stored**; it is retried on the next resume. A missing case is a gap, not a failure. `compare` already restricts itself to shared items.
- **Not the model:**
  - HTTP 402 "insufficient balance" that recurs on one request shape;
  - a reasoning effort the server refused (`rejected` items, ✗ in the reasoning row, `?` = no answer);
  - tool calls returned as text because the gateway cannot parse the model's native format;
  - replies arriving "in one burst" (a buffering gateway: the latency numbers are the gateway's).

### 3. Read the numbers correctly
- **Cut at max_tokens:** `cut` items and "N cut" in a row mean the model spent the budget reasoning. That is a run setting, not missing knowledge. Report how many were cut before ranking. A fair fix raises `--max-tokens` for **every** model and re-runs the affected suites.
- **Uncertainty:** rates carry ±95% CI and n. Only `>` (p < 0.05) in the McNemar column is a real difference; `≈` is a tie, however far apart the percentages look.
- **App suites are small** (9–16 cases per effort), so one case flips a verdict. A critical case that fails at one effort or run but passes at the others is **flaky**, not a capability gap; label it so.
- **Reasoning effort:**
  - The `reasoning` rows say which efforts the server accepts and whether they change thinking.
  - The app rows give a verdict per effort.
  - `best effort` is the READY effort with the fewest tokens per case.
  - Note `fallback` (default refused, retried with `none`) and `rejected` counts.
- **Speed and capacity:** take these from `perf`: TTFT, decode tok/s, prefill, max concurrent users. App `request_seconds` is server time per case; results from before that field carry no timing.

### 4. Read the failures behind every verdict you report
For each failed **critical** app case, and each NOT READY or RISKY verdict, open the item (`text`, `calls`, `missed`) and put it in one class:
1. **Model error:** a wrong number, an invented citation, article or link, a wrong date or month, a broken rule. Quote at most one short line.
2. **Budget:** `cut`, or empty text after long reasoning.
3. **Server or gateway:** `rejected`, `error`, a tool call written as text.
4. **Grader or fixture bug:** the answer is right but a check missed it (Persian digits, a synonym or refusal phrasing, a fixture that does not test what it claims). Fix it in code with a unit check in `test_bench.py`, run the tests, then `--redo` that suite for **every** model.
   - Never loosen a check just to pass one model.
   - Never hand-edit `items.jsonl`.

### 5. Write the report
1. **Bottom line:** one or two sentences on which model to use for what, at which reasoning effort.
2. **Fit table:** app × model. Give the verdict at each model's best effort, with tokens/case, and mark flaky cases.
3. **Real differences:** the suites where `compare` shows `>`, with the accuracy gap and p. Add perf numbers when serving cost matters.
4. **Why models fail:** grouped by the classes in step 4, with case ids and short quotes.
5. **Caveats:** comparability gaps, missing cases, gateway quirks, budget cuts.
6. **Next steps:** the exact commands that close each gap (resume, `--redo`, a larger `--max-tokens` for all models).

Prefer tables to prose, give numbers with units, and name models as their results folders do. Quote model answers sparingly: one line at most, never long Persian passages. If the report is meant for other people, publish it as a document rather than leaving it in chat.
