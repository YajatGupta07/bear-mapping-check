"""Run the same repo-contains-package check on #69's root packages (roots.csv), plus the
version-level repo comparison (the root version's own registry metadata vs the repo #69 used)."""

import collections
import csv
import json
import os
from concurrent.futures import ThreadPoolExecutor

import analyze
import collect
import verify


def entry(r):
    system, name, version = r["system"], r["name"], r["version"]
    mapped = r["repo"].removeprefix("github.com/") or None
    collect.depsdev(system, name, version)
    decl, _ = analyze.declared(system, collect.registry(system, name, version)["body"])
    v = {"mapped": mapped, "declared": decl, "score69": r["score"]}
    if mapped:
        g = collect.github_repo(mapped)
        v["gh_status"] = g["status"]
        v["canon"] = (g["body"] or {}).get("full_name") if g["status"] == 200 else None
    return f"{system}|{name}|{version}", v


def main():
    roots = list(csv.DictReader(open(os.path.join(collect.HERE, "upstream69", "roots.csv"))))
    with ThreadPoolExecutor(8) as ex:
        items = list(ex.map(entry, roots))
        mapped = [it for it in items if it[1]["mapped"]]
        results = dict((k, (o, d)) for k, o, d in ex.map(verify.check, mapped))
    c = collections.Counter()
    out = []
    for key, v in items:
        system = key.split("|")[0]
        outcome = results.get(key, ("no repo mapped", None))[0]
        c[(system, outcome)] += 1
        decl_canon = None
        if v["declared"] and v["mapped"] and v["declared"] != v["mapped"]:
            g = collect.github_repo(v["declared"])
            decl_canon = (g["body"] or {}).get("full_name")
            if (decl_canon or "").lower() != v["mapped"]:
                c[(system, "own metadata names a different repo")] += 1
        flag = not outcome.startswith("match") or "not in repo" in outcome or (
            decl_canon and decl_canon.lower() != v["mapped"])
        out.append({"key": key, "outcome": outcome, "detail": results.get(key, (None, None))[1], **v,
                    "declared_canon": decl_canon, "flag": bool(flag)})
    for k in sorted(c):
        print(f"{c[k]:4d}  {' | '.join(k)}")
    print("\n## needs a look")
    for o in out:
        if o["flag"]:
            print("  ", o["key"], "|", o["mapped"], "| own:", o["declared_canon"] or o["declared"], "|", o["outcome"],
                  "| #69 score", o["score69"])
    json.dump(out, open(os.path.join(collect.HERE, "roots_results.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
