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
DEPLOY  := .deploy/llmbench_key
KEY     ?= $(wildcard $(DEPLOY))

# With a KEY (by default the passphrase-protected deploy key in .deploy/), make push needs no GitHub login:
# one passphrase prompt loads it into a throwaway ssh-agent, GitHub's host key comes from .deploy/known_hosts.
# KEY= (empty) pushes with your own git login instead. README: "Keeping results on GitHub".
WITH_KEY = $(if $(KEY),chmod 600 $(KEY) && eval "$$(ssh-agent -s)" >/dev/null && trap 'ssh-agent -k >/dev/null' EXIT && \
	ssh-add -q $(KEY) && export GIT_SSH_COMMAND="ssh -i $(KEY) -o IdentitiesOnly=yes -o UserKnownHostsFile=$(CURDIR)/.deploy/known_hosts" &&)
REMOTE   = $(if $(KEY),$(shell git remote get-url origin | sed 's|^https://github.com/|git@github.com:|'),origin)

RUN_ARGS = --url $(URL) --model $(MODEL) $(if $(LABEL),--label $(LABEL)) $(if $(API_KEY),--api-key $(API_KEY)) $(ARGS)

.PHONY: run quick suite report compare push deploy-key test vendor

run:      ## full benchmark (hours for reasoning models), resumable: rerun the same command after an interruption
	$(PY) bench.py run $(RUN_ARGS)

quick:    ## ~10 min smoke run (results go to results/<label>-quick)
	$(PY) bench.py run --quick $(RUN_ARGS)

suite:    ## only some suites, e.g. make suite SUITES=agent,rag
	$(PY) bench.py run --suites $(SUITES) $(RUN_ARGS)

report:   ## rebuild report.md, e.g. make report RUN=results/qwen-awq
	$(PY) bench.py report $(RUN)

compare:  ## side-by-side scorecards, e.g. make compare RUNS="results/bf16 results/awq"
	$(PY) bench.py compare $(RUNS)

push:     ## commit results/ and push them to GitHub (asks for the deploy key's passphrase)
	@k="$${OPENAI_API_KEY:-$(API_KEY)}"; if [ -n "$$k" ] && grep -rqF -- "$$k" results/; then echo "not pushing: the API key appears in results/"; exit 1; fi
	git add results/
	git diff --cached --quiet || git -c user.name="$$(git config user.name || echo llmbench)" -c user.email="$$(git config user.email || echo llmbench@localhost)" \
		commit -q -m "results: $$(git diff --cached --name-only | cut -d/ -f2 | sort -u | paste -sd' ' -)"
	@$(WITH_KEY) git pull -q --rebase --autostash $(REMOTE) main && git push -q $(REMOTE) HEAD:main && echo "pushed"

deploy-key: ## once, on your own machine: create the passphrase-protected push key kept in .deploy/
	@test ! -e $(DEPLOY) || { echo "$(DEPLOY) already exists"; exit 1; }
	@echo "Pick a long passphrase (5+ random words): the key file will be public, so it is all that protects it."
	ssh-keygen -q -t ed25519 -a 200 -C llmbench-push -f $(DEPLOY)
	@if ssh-keygen -y -P '' -f $(DEPLOY) >/dev/null 2>&1; then rm -f $(DEPLOY) $(DEPLOY).pub; echo "an empty passphrase is not allowed"; exit 1; fi
	@gh repo deploy-key add $(DEPLOY).pub --allow-write --title llmbench-push 2>/dev/null && echo "added to GitHub as a deploy key" || \
		{ echo "Add this on GitHub: repo Settings > Deploy keys > Add deploy key, tick Allow write access:"; cat $(DEPLOY).pub; }
	git add $(DEPLOY) $(DEPLOY).pub
	@echo 'Then: git commit -m "add push key" && git push'

test:     ## offline self-test against a mock server
	$(PY) test_bench.py

vendor:   ## dev machine only (needs internet): rebuild the bundled Python, datasets, Codex prompt and skills
	bash tools/build_pyenv.sh
	$(PY) tools/fetch_data.py
