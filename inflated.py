"""How many npm packages in sample2 have far more dependents than weekly downloads (dependent counts
inflated by packages that depend on each other)? Flag: weekly downloads < dependent packages."""
import collections
import csv
import json
import os
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import collect

rows = [r for r in csv.DictReader(open(os.path.join(collect.HERE, "sample2", "dependencies.csv"))) if r["system"] == "NPM"]


def weekly(name):  # cached; a fixed window so reruns give the same answer
    e = collect.http_get(f"https://api.npmjs.org/downloads/point/2026-12-07:2026-12-13/{urllib.parse.quote(name, safe='@/')}")
    return (e["body"] or {}).get("downloads")


with ThreadPoolExecutor(2) as ex:  # npm's downloads API rate-limits harder than the others
    dl = list(ex.map(lambda r: weekly(r["name"]), rows))
c = collections.Counter()
flag = []
for r, d in zip(rows, dl):
    dep = int(r["dependents"] or 0)
    c[(r["band"], "n")] += 1
    if d is not None and d < dep:
        c[(r["band"], "downloads < dependents")] += 1
        flag.append((r["band"], r["name"], dep, d))
for b in ("high", "medium", "tail"):
    print(f"{b:7} {c[(b, 'downloads < dependents')]}/{c[(b, 'n')]}")
for f in sorted(flag, key=lambda x: -x[2]):
    print("  ", f)
json.dump(flag, open(os.path.join(collect.HERE, "sample2", "inflated_npm.json"), "w"), indent=1)
