"""Split check118's "no match" links: does the package itself declare the repo #118 used, and is the
link verified by deps.dev? Anything left after that is a candidate wrong link to read by hand."""
import collections
import json
import os

import analyze
import check118
import collect


def main():
    rows = json.load(open(os.path.join(check118.OUT, "results.json")))
    out = collections.Counter()
    left = []
    for r in rows:
        if not r["outcome"].startswith("no match"):
            continue
        system, name, version = r["system"], r["name"], r["version"]
        repo = r["repo"].removeprefix("github.com/").lower()
        if ">" in name:  # deps.dev path name of an npm bundled dependency, e.g. npm>12.2.3>minipass
            out[(system, "bundled dependency (path name, not a registry package)")] += 1
            continue
        decl, _ = analyze.declared(system, collect.registry(system, name, version)["body"])
        dd = analyze.depsdev_repo(collect.depsdev(system, name, version)["body"])
        prov = dd[1] if dd else None
        if decl == repo:
            out[(system, "package declares this repo")] += 1
            continue
        tag = "declares another repo" if decl else "declares no GitHub repo"
        out[(system, f"{tag}, deps.dev {prov}")] += 1
        left.append({**r, "declared": decl, "provenance": prov})
    for k in sorted(out):
        print(f"{out[k]:5d}  {k[0]:6s} {k[1]}")
    json.dump(left, open(os.path.join(check118.OUT, "left.json"), "w"), indent=1, default=str)
    for x in left:
        print("  ", x["system"], x["name"], x["version"], "->", x["repo"], "| declared:", x["declared"], "|", x["provenance"])


if __name__ == "__main__":
    main()
