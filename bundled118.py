"""wg-bear#118: npm bundled dependencies arrive from deps.dev under path names (npm>12.2.3>tar).
OSV knows the package as "tar", so querying the path name returns nothing and the advisory count reads 0.
This re-queries OSV with the real name and version."""
import collections
import csv
import json
import os
import urllib.request

import check118

SNAP = os.path.join(check118.PILOT, "data", "2026-12-17-npm-pypi-top5000", "nodes.csv")


def osv_batch(pkgs):
    hits = {}
    for i in range(0, len(pkgs), 500):
        chunk = pkgs[i:i + 500]
        body = json.dumps({"queries": [{"package": {"name": n, "ecosystem": "npm"}, "version": v} for n, v in chunk]})
        req = urllib.request.Request("https://api.osv.dev/v1/querybatch", body.encode(), {"Content-Type": "application/json"})
        res = json.load(urllib.request.urlopen(req, timeout=60))["results"]
        assert len(res) == len(chunk)
        hits.update({k: [x["id"] for x in r["vulns"]] for k, r in zip(chunk, res) if r.get("vulns")})
    return hits


def main():
    nodes = [n for n in csv.DictReader(open(SNAP)) if ">" in n["name"]]
    real = lambda n: (n["name"].rsplit(">", 1)[1], n["version"])
    pkgs = sorted({real(n) for n in nodes})
    hits = osv_batch(pkgs)
    print(f"bundled nodes: {len(nodes)} in {len({n['root'] for n in nodes})} roots; recorded advisory counts:",
          dict(collections.Counter(n["osv_advisories"] for n in nodes)))
    print(f"no repo link: {sum(not n['repo'] for n in nodes)}")
    print(f"distinct real packages: {len(pkgs)}; with OSV advisories under the real name: {len(hits)}")
    by_root = collections.defaultdict(set)
    for n in nodes:
        if real(n) in hits:
            by_root[n["root"]].add(real(n))
    for root, s in sorted(by_root.items(), key=lambda t: -len(t[1])):
        print(f"  {root}: {len(s)} packages, {sum(len(hits[k]) for k in s)} advisories, e.g. {sorted(s)[:3]}")
    json.dump({f"{n}@{v}": ids for (n, v), ids in hits.items()},
              open(os.path.join(check118.OUT, "bundled_osv.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
