"""report.md + results.json from items.jsonl, and side-by-side compare of runs."""
import json, os


def _load(out):
    items, meta = [], {}
    p = os.path.join(out, "items.jsonl")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            last = {}
            for line in f:
                try:
                    it = json.loads(line)
                    last[(it["suite"], it["id"])] = it  # a re-stored id wins
                except (ValueError, KeyError):
                    pass
            items = list(last.values())
    if os.path.exists(os.path.join(out, "meta.json")):
        with open(os.path.join(out, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
    return items, meta


def build(out, suites):
    items, meta = _load(out)
    rows, sections = [], []
    for name, (_, summarize) in suites.items():
        its = [i for i in items if i["suite"] == name]
        if not its:
            continue
        try:
            r, md = summarize(its, meta)
        except Exception as e:  # a summary bug must not hide the other suites
            r, md = [], "_summary failed: %s_" % e
        rows += r
        sections.append("## %s\n\n%s\n" % (name, md))
    info = meta.get("info", {})
    head = ["# LLM benchmark: %s" % meta.get("label", os.path.basename(out)), "",
            "- model: `%s`  server: %s  url: %s" % (meta.get("model"), info.get("server"), meta.get("url")),
            "- max context: %s  chars/token: %s  quick: %s  updated: %s" % (
                info.get("max_ctx"), {k: round(v, 2) for k, v in (info.get("cpt") or {}).items()},
                meta.get("quick"), meta.get("updated")), "",
            "## Scorecard", "", "| | |", "|---|---|"]
    head += ["| %s | %s |" % (label, val) for _, label, val, _ in rows]
    md = "\n".join(head) + "\n\n" + "\n".join(sections)
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(out, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "scorecard": [{"key": k, "label": l, "value": v, "num": n} for k, l, v, n in rows]},
                  f, indent=1, ensure_ascii=False)
    return os.path.join(out, "report.md")


def compare(dirs, suites):
    runs = []
    for d in dirs:
        build(d, suites)
        with open(os.path.join(d, "results.json"), encoding="utf-8") as f:
            runs.append(json.load(f))
    keys, labels = [], {}
    for r in runs:
        for row in r["scorecard"]:
            if row["key"] not in labels:
                keys.append(row["key"])
                labels[row["key"]] = row["label"]
    names = [r["meta"].get("label", "?") for r in runs]
    lines = ["| | " + " | ".join(names) + " |", "|---|" + "---|" * len(runs)]
    for k in keys:
        vals = [next((x["value"] for x in r["scorecard"] if x["key"] == k), "") for r in runs]
        lines.append("| %s | %s |" % (labels[k], " | ".join(vals)))
    md = "\n".join(lines) + "\n"
    with open("compare.md", "w", encoding="utf-8") as f:
        f.write(md)
    return md
