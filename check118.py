"""Run verify.check on the package -> repo links behind wg-bear#118's well-scored roots.

Input: a checkout of nishantharkut/scorecard-inherited-risk-pilot (PILOT env, default ../pilot118).
Scope: dependencies of roots whose own repo scores >= 7 (the roots #118's headline uses).
npm/PyPI: one check per (package, repo), newest version seen. Cargo: one per version (its links vary by version).
"""
import collections
import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import collect
import verify

PILOT = os.environ.get("PILOT", os.path.join(collect.HERE, "..", "pilot118"))
SNAPS = ["2026-12-17-npm-pypi-top5000", "2026-12-17-cargo-top5000-lock"]  # Cargo headline (53%, 44 roots) uses the lock snapshot
OUT = os.path.join(collect.HERE, "pilot118_check")


def vkey(v):
    return tuple(int(p) if p.isdigit() else 0 for p in v.replace("-", ".").split(".")[:4])


def items():
    picked = {}
    for snap in SNAPS:
        d = os.path.join(PILOT, "data", snap)
        repos = {r["repo"]: r for r in csv.DictReader(open(os.path.join(d, "repos.csv")))}
        nodes = list(csv.DictReader(open(os.path.join(d, "nodes.csv"))))

        def score(rp):
            r = repos.get(rp)
            return float(r["score"]) if r and r["status"].startswith("scored") and r["score"] else None

        own = {(n["ecosystem"], n["root"]): n["repo"] for n in nodes if n["relation"] == "SELF"}
        good = {k for k, rp in own.items() if rp and (score(rp) or 0) >= 7}
        for n in nodes:
            k = (n["ecosystem"], n["root"])
            if k not in good or n["relation"] == "SELF" or not n["repo"] or n["repo"] == own[k]:
                continue
            system = n["ecosystem"].upper()
            ident = (system, n["name"], n["repo"]) + ((n["version"],) if system == "CARGO" else ())
            if ident not in picked or vkey(n["version"]) > vkey(picked[ident]):
                picked[ident] = n["version"]
    return picked


def one(entry):
    (system, name, repo, *_), version = entry
    slug = repo.removeprefix("github.com/")
    g = collect.github_repo(slug)
    v = {"mapped": slug, "gh_status": g["status"], "canon": (g["body"] or {}).get("full_name")}
    key, outcome, detail = verify.check((f"{system}|{name}|{version}", v))
    return {"system": system, "name": name, "version": version, "repo": repo, "canon": v["canon"],
            "outcome": outcome, "detail": detail}


def main():
    work = sorted(items().items())
    print(len(work), "links", collections.Counter(k[0] for k, _ in work), file=sys.stderr)
    with ThreadPoolExecutor(12) as ex:
        rows = list(ex.map(one, work))
    os.makedirs(OUT, exist_ok=True)
    json.dump(rows, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)
    c = collections.Counter((r["system"], r["outcome"].split(" @")[0]) for r in rows)
    for k in sorted(c):
        print(f"{c[k]:5d}  {k[0]:6s} {k[1]}")


if __name__ == "__main__":
    main()
