"""Does the repository a package links to actually contain that package?

For every mapped npm/PyPI package version in per_package.json: fetch the manifest from the linked
repo (npm: <directory>/package.json at the published gitHead, else HEAD; PyPI: pyproject.toml,
setup.cfg or setup.py at HEAD) and compare the declared name. If the expected spot holds another
package, search the repo tree for a manifest with the right name. Links deps.dev marks as attested
are a control group: they should all verify. Offline on rerun (cache/).
"""

import collections
import json
import re
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import collect

MANIFESTS = {"NPM": ("package.json",), "PYPI": ("pyproject.toml", "setup.cfg", "setup.py"), "CARGO": ("Cargo.toml",)}
TREE_MANIFESTS = 300  # shortcut: only the first 300 manifests of a huge monorepo are searched; raise if many "not found"


def raw(slug, ref, path):
    url = f"https://raw.githubusercontent.com/{slug}/{ref}/{path}"

    def fetch():
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bear-mapping-study"}), timeout=30) as r:
                return {"status": r.status, "body": r.read().decode("utf-8", "replace")}
        except urllib.error.HTTPError as e:
            return {"status": e.code if e.code < 500 and e.code != 429 else None, "body": None}
        except Exception as e:
            return {"status": None, "body": None, "error": repr(e)}

    return collect.cached("RAW " + url, fetch)


def gh(path):
    def fetch():
        p = subprocess.run(["gh", "api", path], capture_output=True, text=True)
        if p.returncode == 0:
            return {"status": 200, "body": json.loads(p.stdout)}
        return {"status": 404 if ("Not Found" in p.stderr or "No commit found" in p.stderr or "422" in p.stderr) else None,
                "body": None, "error": p.stderr.strip()[:300]}

    return collect.cached("GHAPI " + path, fetch)


def pep503(n):
    return re.sub(r"[-_.]+", "-", n).lower()


def manifest_name(system, path, text):
    """Package name a manifest declares, or None."""
    if not text:
        return None
    try:
        if path.endswith("package.json"):
            return json.loads(text).get("name")
        if path.endswith("Cargo.toml"):
            return (tomllib.loads(text).get("package") or {}).get("name")
        if path.endswith("pyproject.toml"):
            d = tomllib.loads(text)
            return (d.get("project") or {}).get("name") or ((d.get("tool") or {}).get("poetry") or {}).get("name")
    except Exception:
        return None
    m = re.search(r"""^\s*name\s*[=:]\s*['"]?([A-Za-z0-9_.\-]+)""" if path.endswith("setup.cfg")
                  else r"""\bname\s*=\s*['"]([A-Za-z0-9_.\-]+)['"]""", text, re.M)
    return m.group(1) if m else None


def same(system, a, b):
    return a is not None and (pep503(a) == pep503(b) if system == "PYPI" else a == b)


def manifests_at(system, slug, ref, directory):
    base = (directory.strip("/") + "/") if directory else ""
    names = list(MANIFESTS[system])
    found = []
    for n in names:
        e = raw(slug, ref, base + n)
        if e["status"] == 200:
            found.append((base + n, manifest_name(system, n, e["body"])))
        elif e["status"] is None:
            found.append((base + n, "<transient>"))
    return found


def tree_search(system, slug, ref, name):
    t = gh(f"repos/{slug}/git/trees/{ref}?recursive=1")
    if t["status"] != 200:
        return None
    want = MANIFESTS[system]
    paths = [x["path"] for x in t["body"].get("tree", []) if x["path"].rsplit("/", 1)[-1] in want
             and "node_modules/" not in x["path"] and not re.search(r"(^|/)(test|tests|fixtures?|examples?)/", x["path"])]
    for p in sorted(paths, key=lambda p: p.count("/"))[:TREE_MANIFESTS]:
        e = raw(slug, ref, p)
        if e["status"] == 200 and same(system, manifest_name(system, p, e["body"]), name):
            return p
    return False


def mentions(system, slug, ref, name):
    """Does a root build file name this exact package (e.g. optionalDependencies, a publish script)?"""
    files = {"NPM": ["package.json", "scripts/publish.js", "npm/package.json", "Cargo.toml", "lerna.json"],
             "PYPI": ["pyproject.toml", "setup.py", "setup.cfg"], "CARGO": ["Cargo.toml"]}[system]
    for f in files:
        e = raw(slug, ref, f)
        if e["status"] == 200 and re.search(r'["\'/\s]' + re.escape(name) + r'["\'/\s@]', e["body"]):
            return True
    return False


def check(item):
    key, v = item
    system, name, version = key.split("|")
    slug = v.get("canon") or v["mapped"]
    if v.get("gh_status") != 200:
        return key, "repo unavailable", None
    reg = collect.registry(system, name, version)["body"] or {}
    if system == "CARGO":  # .cargo_vcs_info.json: published commit and crate path, absent if not packaged from git
        vcs = reg.get("vcs") or {}
        directory, git_head = vcs.get("path_in_vcs") or None, (vcs.get("git") or {}).get("sha1")
    else:
        repo = reg.get("repository") if system == "NPM" else None
        directory = repo.get("directory") if isinstance(repo, dict) else None
        git_head = reg.get("gitHead") if system == "NPM" else None
    ref, where = (git_head, "commit") if git_head else ("HEAD", "HEAD")
    found = manifests_at(system, slug, ref, directory)
    # Ask the API about the commit only when the file fetch at it failed; a hit already proves it exists.
    if git_head and not found and gh(f"repos/{slug}/commits/{git_head}")["status"] == 404:
        ref, where = "HEAD", "HEAD (published commit not in repo)"
        found = manifests_at(system, slug, ref, directory)
    if any(n == "<transient>" for _, n in found):
        return key, "transient", None
    if any(same(system, n, name) for _, n in found):
        return key, f"match @{where}", found
    hit = tree_search(system, slug, ref, name)
    if hit:
        return key, f"match elsewhere in repo @{where}", hit
    if hit is None:
        return key, "transient", None
    if mentions(system, slug, ref, name):
        return key, f"plausible: repo files mention the name (generated or removed package) @{where}", found
    if found and any(n for _, n in found):
        return key, f"no match: manifest names another package @{where}", found
    return key, f"no match: no manifest found @{where}", found


def main():
    per = json.load(open(f"{collect.HERE}/per_package.json"))
    attested = set()
    for key in per:
        s, n, ver = key.split("|")
        rel = (collect.depsdev(s, n, ver)["body"] or {}).get("relatedProjects", [])
        if any(p.get("relationType") == "SOURCE_REPO" and p.get("relationProvenance") != "UNVERIFIED_METADATA" for p in rel):
            attested.add(key)
    items = [(k, v) for k, v in per.items() if v.get("mapped")]
    with ThreadPoolExecutor(16) as ex:
        results = list(ex.map(check, items))
    c = collections.Counter()
    bad = []
    for key, outcome, detail in results:
        group = "attested" if key in attested else "unverified"
        c[(key.split("|")[0], group, outcome)] += 1
        if outcome.startswith("no match") or "not in repo" in outcome:
            bad.append((group, key, per[key].get("canon") or per[key]["mapped"], outcome, detail))
    for k in sorted(c):
        print(f"{c[k]:5d}  {' | '.join(k)}")
    print(f"\n## needs a look ({len(bad)})")
    for b in bad:
        print("  ", b)
    json.dump([list(r) for r in results], open(f"{collect.HERE}/verify_results.json", "w"), indent=1, default=str)
    print("transient:", sum(1 for r in results if r[1] == "transient"), file=sys.stderr)


if __name__ == "__main__":
    main()
