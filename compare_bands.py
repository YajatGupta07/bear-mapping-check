"""Error rates by popularity band for sample2 (build_sample2.py). Offline: reads sample2 outputs + cache."""
import collections
import csv
import json
import os

import collect

S = os.path.join(collect.HERE, "sample2")
band = {(r["system"], r["name"], r["version"]): r["band"] for r in csv.DictReader(open(os.path.join(S, "dependencies.csv")))}
per = json.load(open(os.path.join(S, "per_package.json")))
ver = {k: o for k, o, _ in json.load(open(os.path.join(S, "verify_results.json")))}

METRICS = ["n", "no GitHub repo mapped", "repo gone (404)", "repo renamed", "repo archived",
           "Scorecard by lowercase id", "Scorecard only via right casing", "verified at published commit",
           "own metadata: different repo", "published commit not in repo", "package not found in repo"]
t = collections.defaultdict(collections.Counter)
examples = collections.defaultdict(list)
for key, v in per.items():
    system, name, version = key.split("|")
    cell = t[(system, band[(system, name, version)])]
    cell["n"] += 1
    if not v.get("mapped"):
        cell["no GitHub repo mapped"] += 1
        continue
    if v.get("gh_status") == 404:
        cell["repo gone (404)"] += 1
    canon = v.get("canon") or ""
    if canon and canon.lower() != v["mapped"]:
        cell["repo renamed"] += 1
    g = collect.github_repo(v["mapped"])
    if (g["body"] or {}).get("archived"):
        cell["repo archived"] += 1
    m, c = v.get("sc_mapped") or [None], v.get("sc_canon") or [None]
    if m[0] == 200:
        cell["Scorecard by lowercase id"] += 1
    elif c[0] == 200:
        cell["Scorecard only via right casing"] += 1
    o = ver.get(key, "")
    if o.startswith("match") and "@commit" in o:
        cell["verified at published commit"] += 1
    if "not in repo" in o:
        cell["published commit not in repo"] += 1
        examples["commit not in repo"].append(f"{key} -> {canon or v['mapped']}: {o}")
    elif o.startswith("no match"):
        cell["package not found in repo"] += 1
        examples["not found"].append(f"{key} -> {canon or v['mapped']}: {o}")
    if v.get("declared") and v["declared"] != v["mapped"]:
        dg = collect.github_repo(v["declared"])
        if ((dg["body"] or {}).get("full_name") or "").lower() != v["mapped"]:
            cell["own metadata: different repo"] += 1
            examples["different repo"].append(f"{key}: deps.dev {v['mapped']} / own {v['declared']}")

rows = []
for system in ("NPM", "PYPI", "CARGO"):
    for b in ("high", "medium", "tail"):
        cell = t[(system, b)]
        rows.append({"ecosystem": system, "band": b, **{k: cell[k] for k in METRICS}})
with open(os.path.join(S, "bands.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
print("eco   band    " + " | ".join(f"{m[:22]:>22}" for m in METRICS))
for r in rows:
    print(f"{r['ecosystem']:5} {r['band']:7} " + " | ".join(f"{r[m]:>22}" for m in METRICS))
for k, ex in examples.items():
    print(f"\n## {k} ({len(ex)})")
    for e in ex:
        print("  ", e)
