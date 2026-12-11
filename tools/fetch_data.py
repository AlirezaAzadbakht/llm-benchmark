#!/usr/bin/env python3
"""Dev machine only: pulls everything the benchmark ships with (stdlib, needs internet).

- eval subsets  -> data/*.jsonl   (seeded samples, pre-shuffled; --quick takes the first N)
- Codex prompt  -> agent/codex_prompt.md
- OpenAI spreadsheet skill -> agent/skills/spreadsheet/
Sources and licenses are listed in data/SOURCES.md.
"""
import json, os, random, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HF = "https://datasets-server.huggingface.co"
SKILLS_COMMIT = "e6afb0d74cc75d220df2faf3dd6c635c2dc6a108"  # last openai/skills commit before spreadsheet skill removal
CODEX_PROMPT = "https://raw.githubusercontent.com/openai/codex/main/codex-rs/models-manager/prompt.md"


def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except Exception as e:  # rate limits / flaky network
            if i == tries - 1:
                raise
            print("retry", url, e, file=sys.stderr)
            time.sleep(5 * 2 ** i)


def hf(endpoint, **q):
    return json.loads(get(HF + endpoint + "?" + urllib.parse.urlencode(q)))


def rows_at(dataset, config, offsets, where=None, split="test"):
    """Rows at the given offsets, fetched one 100-row page at a time (the API rate-limits bursts)."""
    pages = {}
    for p in sorted(set(o // 100 for o in offsets)):
        q = dict(dataset=dataset, config=config, split=split, offset=p * 100, length=100)
        if where:
            q["where"] = where
        pages[p] = [r["row"] for r in hf("/filter" if where else "/rows", **q)["rows"]]
    return [pages[o // 100][o % 100] for o in offsets]


def write(name, items):
    with open(os.path.join(ROOT, "data", name), "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    print("wrote", name, len(items))


def mmlu_pro(per_cat=30):
    cats = ["biology", "business", "chemistry", "computer science", "economics", "engineering", "health",
            "history", "law", "math", "other", "philosophy", "physics", "psychology"]
    rng, out = random.Random(1), []
    for c in cats:
        where = "\"category\"='%s'" % c
        total = hf("/filter", dataset="TIGER-Lab/MMLU-Pro", config="default", split="test", where=where,
                   offset=0, length=1)["num_rows_total"]
        for r in rows_at("TIGER-Lab/MMLU-Pro", "default", rng.sample(range(total), per_cat), where):
            out.append({"id": "mmlupro-%s" % r["question_id"], "category": c, "question": r["question"],
                        "options": r["options"], "answer": r["answer"]})
    rng.shuffle(out)
    write("mmlu_pro.jsonl", out)


def supergpqa(n=400):
    """Graduate-level 10-option MCQ, 'hard' rows only: frontier models still have headroom here (GSM8K is saturated)."""
    where = "\"difficulty\"='hard'"
    total = hf("/filter", dataset="m-a-p/SuperGPQA", config="default", split="train", where=where, offset=0, length=1)["num_rows_total"]
    rows = rows_at("m-a-p/SuperGPQA", "default", random.Random(4).sample(range(total), n), where, split="train")
    write("supergpqa.jsonl", [{"id": "sgpqa-%s" % r["uuid"], "category": r["discipline"], "question": r["question"],
                               "options": r["options"], "answer": r["answer_letter"]} for r in rows])


def global_mmlu(n=300):
    total = hf("/rows", dataset="CohereLabs/Global-MMLU", config="en", split="test", offset=0, length=1)["num_rows_total"]
    offs = random.Random(3).sample(range(total), n)
    for lang in ("en", "fa"):
        rows = rows_at("CohereLabs/Global-MMLU", lang, offs)
        write("gmmlu_%s.jsonl" % lang, [{"id": "gmmlu-%s" % r["sample_id"], "subject": r["subject"], "question": r["question"],
                                         "options": [r["option_a"], r["option_b"], r["option_c"], r["option_d"]],
                                         "answer": r["answer"]} for r in rows])


def agent_assets():
    with open(os.path.join(ROOT, "agent", "codex_prompt.md"), "wb") as f:
        f.write(get(CODEX_PROMPT))
    tree = json.loads(get("https://api.github.com/repos/openai/skills/git/trees/%s?recursive=1" % SKILLS_COMMIT))["tree"]
    pre = "skills/.curated/spreadsheet/"
    for t in tree:
        p = t["path"]
        if t["type"] == "blob" and p.startswith(pre) and not p.endswith((".png", ".svg")):
            dst = os.path.join(ROOT, "agent", "skills", "spreadsheet", p[len(pre):])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as f:
                f.write(get("https://raw.githubusercontent.com/openai/skills/%s/%s" % (SKILLS_COMMIT, p)))
    print("wrote agent assets")


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    for fn in (agent_assets, supergpqa, global_mmlu, mmlu_pro):
        if len(sys.argv) < 2 or fn.__name__ in sys.argv[1:]:
            fn()
