# Thin wrappers over bench.py. Example: make run URL=http://10.0.0.5:8000/v1 LABEL=qwen-awq
URL     ?= http://localhost:8000/v1
MODEL   ?= auto
LABEL   ?=
API_KEY ?=
SUITES  ?= all
ARGS    ?=
RUN     ?=
RUNS    ?= $(wildcard results/*)
PY      ?= python3
KEY     ?=

# KEY set: push over SSH with that deploy key, no GitHub login needed (README: "Keeping results on GitHub")
GIT_SSH = $(if $(KEY),GIT_SSH_COMMAND="ssh -i $(KEY) -o IdentitiesOnly=yes")
REMOTE  = $(if $(KEY),$(shell git remote get-url origin | sed 's|^https://github.com/|git@github.com:|'),origin)

RUN_ARGS = --url $(URL) --model $(MODEL) $(if $(LABEL),--label $(LABEL)) $(if $(API_KEY),--api-key $(API_KEY)) $(ARGS)

.PHONY: run quick suite report compare push test vendor

run:      ## full benchmark (~45 min), resumable: rerun the same command after an interruption
	$(PY) bench.py run $(RUN_ARGS)

quick:    ## ~10 min smoke run (results go to results/<label>-quick)
	$(PY) bench.py run --quick $(RUN_ARGS)

suite:    ## only some suites, e.g. make suite SUITES=agent,rag
	$(PY) bench.py run --suites $(SUITES) $(RUN_ARGS)

report:   ## rebuild report.md, e.g. make report RUN=results/qwen-awq
	$(PY) bench.py report $(RUN)

compare:  ## side-by-side scorecards, e.g. make compare RUNS="results/bf16 results/awq"
	$(PY) bench.py compare $(RUNS)

push:     ## commit results/ and push to GitHub, e.g. make push KEY=~/.ssh/llmbench_key
	@k="$${OPENAI_API_KEY:-$(API_KEY)}"; if [ -n "$$k" ] && grep -rqF -- "$$k" results/; then echo "not pushing: the API key appears in results/"; exit 1; fi
	git add results/
	git diff --cached --quiet || git -c user.name="$$(git config user.name || echo llmbench)" -c user.email="$$(git config user.email || echo llmbench@localhost)" \
		commit -q -m "results: $$(git diff --cached --name-only | cut -d/ -f2 | sort -u | paste -sd' ' -)"
	$(GIT_SSH) git pull -q --rebase --autostash $(REMOTE) main
	$(GIT_SSH) git push $(REMOTE) HEAD:main

test:     ## offline self-test against a mock server
	$(PY) test_bench.py

vendor:   ## dev machine only (needs internet): rebuild the bundled Python, datasets, Codex prompt and skills
	bash tools/build_pyenv.sh
	$(PY) tools/fetch_data.py
