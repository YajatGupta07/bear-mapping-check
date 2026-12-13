"""Recompute wg-bear#69's question 2 (share of well-scored roots with a weak dependency) from its
published CSVs, then again with the package -> repo corrections from verify.py. Offline except for
the Scorecard lookups of corrected repos, which go through collect's cache."""

import csv
import json
import os
import re
from collections import defaultdict

import collect

HERE = collect.HERE
UP = os.path.join(HERE, "upstream69")
WELL = 7.0
THRESHOLDS = range(1, 10)


def load():
    roots = list(csv.DictReader(open(os.path.join(UP, "roots.csv"))))
    deps = list(csv.DictReader(open(os.path.join(UP, "dependencies.csv"))))
    return roots, deps


def num(s):
    return float(s) if s not in ("", None) else None


def q2(roots, deps, dep_score, root_score):
    """{(ecosystem, t): (hits, n)} with #69's rule: a root counts if any dependency has score < t;
    a dependency with no score is no data, not weak."""
    by_root = defaultdict(list)
    for d in deps:
        by_root[d["root"]].append(d)
    out = {}
    for t in THRESHOLDS:
        for eco in ("NPM", "PYPI", "CARGO", "ALL"):
            hits = n = 0
            for r in roots:
                if eco not in ("ALL", r["system"]):
                    continue
                s = root_score(r)
                if s is None or s < WELL:
                    continue
                n += 1
                hits += any((x := dep_score(d)) is not None and x < t for d in by_root[f"{r['system']}/{r['name']}"])
            out[(eco, t)] = (hits, n)
    return out


def check_baseline(base):
    """Our reproduction must match #69's results.csv exactly."""
    want = {}
    for row in csv.DictReader(open(os.path.join(UP, "results.csv"))):
        m = re.fullmatch(r"Overall score < (\d)", row["definition"])
        if m:
            want[(row["ecosystem"], int(m.group(1)))] = (int(row["roots_with_weak_dependency"]), int(row["well_scored_roots"]))
    bad = {k: (base[k], v) for k, v in want.items() if base[k] != v}
    assert not bad, f"baseline does not reproduce #69: {bad}"
    return len(want)


def fresh_score(slug):
    """Scorecard overall for owner/repo, or None (missing, or older than #69's 90-day rule)."""
    e = collect.scorecard(slug)
    b = e["body"] or {}
    if e["status"] != 200 or "score" not in b or (b.get("date") or "")[:10] < "2026-09-01":
        return None
    return b["score"]


def corrections():
    """(system, name, version) -> corrected score, with the reason. Built from verify.py results."""
    res = json.load(open(os.path.join(HERE, "verify_results.json")))
    fixes = {}
    for key, outcome, _ in res:
        system, name, version = key.split("|")
        k = (system, name, version)
        if name.startswith("@typescript/typescript-"):
            fixes[k] = (fresh_score("microsoft/typescript-go"), "built from microsoft/typescript-go")
        elif name in ("@xtuc/long", "@bcoe/v8-coverage", "natural-compare"):
            fixes[k] = (None, "republished / links another package's repo")
        elif name.startswith("trust-dns-"):
            continue  # false positive: bluejekyll/trust-dns now redirects to hickory-dns, which has the commit
        elif system == "CARGO" and outcome.startswith("no match"):
            fixes[k] = (None, "old crate removed from linked repo")
        elif "not in repo" in outcome:
            fixes[k] = (None, "published commit not in linked repo")
        elif outcome.startswith("no match") and name.startswith("babel-"):
            fixes[k] = (None, "Babel 6, removed from babel/babel")
    # Cargo: deps.dev gives an old version the crate's current repo; use the repo that version's own
    # Cargo.toml names when it is a different repo (not a rename GitHub redirects).
    per = json.load(open(os.path.join(HERE, "per_package.json")))
    for key, v in per.items():
        system, name, version = key.split("|")
        if system != "CARGO" or not v.get("declared") or not v.get("mapped") or v["declared"] == v["mapped"]:
            continue
        g = collect.github_repo(v["declared"])
        canon = (g["body"] or {}).get("full_name")
        if canon and canon.lower() != v["mapped"]:
            fixes[(system, name, version)] = (fresh_score(canon), f"version's own Cargo.toml repo {canon}")
    fixes[("PYPI", "virtualenv", "21.15.6")] = (fresh_score("pypa/virtualenv"), "attested repo pypa/virtualenv, not the funding link")
    return fixes


ROOT_FIXES = {("NPM", "typescript"): "microsoft/typescript-go"}  # gitHead 2bd066d8 is in typescript-go (hand-checked)


def main():
    roots, deps = load()
    root_score = lambda r: num(r["score"])
    dep_score = lambda d: num(d["score"])
    base = q2(roots, deps, dep_score, root_score)
    n = check_baseline(base)
    print(f"baseline reproduces #69 results.csv on all {n} 'Overall score < t' rows\n")

    fixes = corrections()
    hard = {k: v for k, v in fixes.items() if not v[1].startswith(("Babel 6", "published commit", "old crate"))}
    fixed_dep = lambda table: (lambda d: table[(d["system"], d["name"], d["version"])][0]
                               if (d["system"], d["name"], d["version"]) in table else num(d["score"]))
    fixed_root = lambda r: (fresh_score(ROOT_FIXES[(r["system"], r["name"])])
                            if (r["system"], r["name"]) in ROOT_FIXES else num(r["score"]))
    scen = {
        "A wrong repos fixed": q2(roots, deps, fixed_dep(hard), fixed_root),
        "B A + code-absent as no data": q2(roots, deps, fixed_dep(fixes), fixed_root),
        "C A + code-absent as weak (worst case)": q2(
            roots, deps,
            lambda d: (0.0 if (k := (d["system"], d["name"], d["version"])) in fixes and fixes[k][0] is None
                       and not fixes[k][1].startswith("built from") else fixed_dep(hard)(d)),
            fixed_root),
    }
    from collections import Counter
    print("corrections:", Counter(re.sub(r" \S+/\S+$", " <repo>", v[1]) for v in fixes.values()))
    for k, v in sorted(fixes.items()):
        if v[1].startswith("version's own"):
            print("  ", "@".join(k[1:]), v)
    print("typescript-go Scorecard:", fresh_score("microsoft/typescript-go"),
          "| pypa/virtualenv:", fresh_score("pypa/virtualenv"))
    print("\nshare of well-scored roots with a weak dependency (hits/n)")
    print(f"{'eco':5} {'t':>2}  {'#69':>9}  " + "  ".join(f"{s[:1]:>9}" for s in scen))
    rows = []
    for eco in ("NPM", "PYPI", "CARGO", "ALL"):
        for t in THRESHOLDS:
            cells = [base[(eco, t)]] + [s[(eco, t)] for s in scen.values()]
            fmt = lambda c: f"{c[0]}/{c[1]}" if c[1] else "-"
            mark = " *" if len({(c[0], c[1]) for c in cells}) > 1 else ""
            print(f"{eco:5} {t:>2}  " + "  ".join(f"{fmt(c):>9}" for c in cells) + mark)
            rows.append({"ecosystem": eco, "threshold": t, "issue69": fmt(cells[0]),
                         **{k: fmt(c) for k, c in zip(scen, cells[1:])}})
    with open(os.path.join(HERE, "rerun_q2.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print("\n* = differs from #69. Scenarios: " + "; ".join(scen))


if __name__ == "__main__":
    main()
