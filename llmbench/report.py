"""report.md + results.json from items.jsonl, and side-by-side compare of runs."""
import json, math, os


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
    names = [os.path.basename(os.path.normpath(d)) for d in dirs]  # dir names: a quick run and a full run share a label
    lines = ["| | " + " | ".join(names) + " |", "|---|" + "---|" * len(runs)]
    for k in keys:
        vals = [next((x["value"] for x in r["scorecard"] if x["key"] == k), "") for r in runs]
        lines.append("| %s | %s |" % (labels[k], " | ".join(vals)))
    md = "\n".join(lines) + "\n\n" + separation(dirs, names)
    with open("compare.md", "w", encoding="utf-8") as f:
        f.write(md)
    return md


def mcnemar(b, c):
    """Exact two-sided McNemar p from discordant counts: b = items only run A got right, c = only run B."""
    n, k = b + c, min(b, c)
    return 1.0 if not n else min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def separation(dirs, names):
    """Paired view: every run answers the same items, so compare them item by item, not by overlapping CIs."""
    groups = {}  # "suite[.set]" -> run index -> {id: passed}
    for r, d in enumerate(dirs):
        for i in _load(d)[0]:
            if i["suite"] == "perf":
                continue
            g = i["suite"] + ("." + i["set"] if i.get("set") else "")
            groups.setdefault(g, {}).setdefault(r, {})[i["id"]] = i["score"] >= 1 if "score" in i else bool(i.get("ok"))
    out = ["## Can these runs be told apart?", "",
           "Only the items every run answered. Neighbours are compared item by item (exact McNemar test): `>` means p < 0.05, "
           "a real difference; `≈` means this suite can't tell them apart. **all pass** is the share of items every run "
           "got right: when it is high, the suite is too easy to rank these models.", "",
           "| suite | items | all pass | ranking (accuracy on shared items) |", "|---|---|---|---|"]
    for g in sorted(groups):
        runs = groups[g]
        if len(runs) < len(dirs):
            continue
        ids = set.intersection(*(set(v) for v in runs.values()))
        if not ids:
            continue
        acc = sorted(((sum(runs[r][i] for i in ids) / len(ids), r) for r in runs), reverse=True)
        cells = ["%s %.1f%%" % (names[acc[0][1]], 100 * acc[0][0])]
        for (_, a), (pb, b) in zip(acc, acc[1:]):
            p = mcnemar(sum(runs[a][i] and not runs[b][i] for i in ids), sum(runs[b][i] and not runs[a][i] for i in ids))
            cells.append("%s (p=%.2g) %s %.1f%%" % (">" if p < 0.05 else "≈", p, names[b], 100 * pb))
        allp = sum(all(runs[r][i] for r in runs) for i in ids)
        out.append("| %s | %d | %.0f%% | %s |" % (g, len(ids), 100 * allp / len(ids), " ".join(cells)))
    return "\n".join(out) + "\n"
