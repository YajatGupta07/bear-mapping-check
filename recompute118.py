"""#118's headline (median share of dependency repos below 5, roots scoring >= 7, >= MIN scored deps),
recomputed with and without the links check118.py found pointing at a repo that does not hold the package."""
import collections
import csv
import json
import os
import statistics
import sys

import check118

MIN = int(os.environ.get("MIN", "10"))


def bad_links():
    path = os.path.join(check118.OUT, "results.json")
    if not os.path.exists(path):
        return set()
    return {(r["system"], r["name"], r["repo"]) + ((r["version"],) if r["system"] == "CARGO" else ())
            for r in json.load(open(path)) if r["outcome"].startswith("no match")}


def shares(snap, bad):
    d = os.path.join(check118.PILOT, "data", snap)
    repos = {r["repo"]: r for r in csv.DictReader(open(os.path.join(d, "repos.csv")))}
    nodes = list(csv.DictReader(open(os.path.join(d, "nodes.csv"))))

    def score(rp):
        r = repos.get(rp)
        s = float(r["score"]) if r and r["status"].startswith("scored") and r["score"] else None
        return s if s is not None and 0 <= s <= 10 else None

    own = {(n["ecosystem"], n["root"]): n["repo"] for n in nodes if n["relation"] == "SELF"}
    deps = collections.defaultdict(set)
    for n in nodes:
        k = (n["ecosystem"], n["root"])
        if n["relation"] == "SELF" or not n["repo"] or n["repo"] == own[k]:
            continue
        system = n["ecosystem"].upper()
        ident = (system, n["name"], n["repo"]) + ((n["version"],) if system == "CARGO" else ())
        if ident in bad:
            continue
        deps[(n["ecosystem"], own[k] or "pkg:" + n["root"])].add(n["repo"])
    out = collections.defaultdict(dict)
    for (eco, rp), rs in deps.items():
        s = score(rp)
        if s is None or s < 7:
            continue
        sc = [x for r in rs if (x := score(r)) is not None]
        if len(sc) >= MIN:
            out[eco][rp] = sum(x < 5 for x in sc) / len(sc)
    return out


def main():
    bad = bad_links()
    print(f"links flagged as wrong repo: {len(bad)}; minimum scored deps: {MIN}")
    for snap in check118.SNAPS:
        before, after = shares(snap, set()), shares(snap, bad)
        for eco in before:
            b, a = before[eco], after.get(eco, {})
            moved = {rp: (b[rp], a.get(rp)) for rp in b if a.get(rp) != b[rp]}
            print(f"{eco}: {len(b)} roots, median {100*statistics.median(b.values()):.0f}% -> "
                  f"{len(a)} roots, median {100*statistics.median(a.values()):.0f}%; roots whose share moved: {len(moved)}")
            for rp, (x, y) in sorted(moved.items(), key=lambda t: -abs((t[1][1] or 0) - t[1][0]))[:8]:
                print(f"    {rp}: {100*x:.0f}% -> {'dropped' if y is None else f'{100*y:.0f}%'}")


if __name__ == "__main__":
    main()
