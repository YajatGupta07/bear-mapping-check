"""Build a popularity-banded sample (wg-bear#44's three-band idea) to see whether the mapping
errors found in #69's top-package sample hold for less popular packages.

Population: packages.ecosyste.ms, ranked by dependent_packages_count (snapshot date recorded).
Bands by rank: high 1-1,000; medium 1,001-20,000; tail 20,001-100,000 (npm's API stops at 100,000).
Per band and ecosystem: 10 random pages of 1,000 (high has only page 1), 10 random packages per
page, seed 2027. This is a cluster sample: fine for error rates, report it as such.
Each package's latest version gets the repo deps.dev reports for it, the join #69 uses.
Writes sample2/dependencies.csv in the same shape collect.py reads.
"""

import csv
import json
import os
import random
import re
import time

import collect

SEED = 2027
REGISTRIES = {"NPM": "npmjs.org", "PYPI": "pypi.org", "CARGO": "crates.io"}
BANDS = {"high": (1, 1), "medium": (2, 20), "tail": (21, 100)}  # page ranges, 1,000 per page
PAGES, PER_PAGE_PICK = 10, 10


def page(registry, n):
    url = (f"https://packages.ecosyste.ms/api/v1/registries/{registry}/packages"
           f"?sort=dependent_packages_count&order=desc&per_page=1000&page={n}")
    return collect.http_get(url, timeout=180)  # 1,000-package pages are slow to generate


def depsdev_repo(system, name, version):
    for link in (collect.depsdev(system, name, version)["body"] or {}).get("links", []):
        if link.get("label") == "SOURCE_REPO":
            m = re.search(r"github\.com[/:]([^/\s]+)/([^/\s#?]+)", link.get("url", ""))
            if m:  # same normalisation as #69's source_repo()
                return f"github.com/{m.group(1)}/{m.group(2).removesuffix('.git')}".lower()
    return ""


def main():
    rng = random.Random(SEED)
    os.makedirs(os.path.join(collect.HERE, "sample2"), exist_ok=True)
    rows, meta = [], {"seed": SEED, "built_at": time.strftime("%Y-%m-%d"), "bands": BANDS}
    for system, registry in REGISTRIES.items():
        for band, (lo, hi) in BANDS.items():
            pages = list(range(lo, hi + 1))
            chosen = sorted(rng.sample(pages, min(PAGES, len(pages))))
            per_page = 100 if len(chosen) == 1 else PER_PAGE_PICK
            for n in chosen:
                e = page(registry, n)
                pkgs = [p for p in (e["body"] or []) if p.get("latest_release_number")]
                if e["status"] != 200 or not pkgs:
                    print(f"skip {system} page {n}: status {e['status']}")
                    continue
                for p in rng.sample(pkgs, min(per_page, len(pkgs))):
                    name, version = p["name"], p["latest_release_number"]
                    rows.append({"system": system, "name": name, "version": version,
                                 "repo": depsdev_repo(system, name, version), "band": band,
                                 "rank_page": n, "dependents": p.get("dependent_packages_count")})
            print(system, band, sum(1 for r in rows if r["system"] == system and r["band"] == band))
    with open(os.path.join(collect.HERE, "sample2", "dependencies.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    json.dump(meta, open(os.path.join(collect.HERE, "sample2", "sample_meta.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
