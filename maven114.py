"""Check the Maven rows of wg-bear#114's pilot (SxBxcoder/bear-inherited-risk-pilot).

For each Maven package version in results/study_results.json:
  - repo from the version's own POM <scm> (following <parent> POMs), vs deps.dev SOURCE_REPO
  - GitHub's canonical name for the repo (catches casing and transfers), or gone
  - Scorecard under the pilot's id, the canonical id, and the old name if the repo moved
  - whether the repo has a tag for the version
  - whether the version is a pre-release, and its publish date

Usage: python3 maven114.py PILOT_DIR   (writes pilot114_check/maven.json and report.txt)
"""

import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(__file__).parent / "pilot114_check"
CENTRAL = "https://repo1.maven.org/maven2"
PRE = re.compile(r"(?i)(alpha|beta|[-.]rc\d*|[-.]m\d+$|snapshot|[-.]cr\d*|preview|9999)")
_cache = {}


def get(url, as_json=False):
    if url in _cache:
        return _cache[url]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bear-mapping-check"}), timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
            val = json.loads(body) if as_json else body
    except urllib.error.HTTPError:
        val = None
    _cache[url] = val
    return val


def pom(group, artifact, version):
    txt = get(f"{CENTRAL}/{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}.pom")
    if not txt:
        return None
    try:
        root = ET.fromstring(txt)
    except ET.ParseError:
        return None
    for el in root.iter():  # drop the POM namespace
        el.tag = el.tag.split("}")[-1]
    return root


def github_slug(text):
    # Apache projects name gitbox in <scm>; each gitbox repo has a GitHub mirror apache/<name>
    g = re.search(r"gitbox\.apache\.org/repos/asf(?:\?p=|/)([\w.-]+?)(?:\.git)?(?:[/;#?].*)?$", text or "")
    if g:
        return f"apache/{g.group(1)}"
    m = re.search(r"github\.com[:/]+([\w.-]+)/([\w.-]+?)(?:\.git)?(?:[/#?].*)?$", text or "")
    return f"{m.group(1)}/{m.group(2)}" if m else None


def pom_repo(group, artifact, version, depth=0):
    """(raw scm text, github slug or None, pom level it came from). Follows <parent>."""
    root = pom(group, artifact, version)
    if root is None:
        return None, None, "no pom"
    scm = root.find("scm")
    raw = None
    if scm is not None:
        for tag in ("url", "connection", "developerConnection"):
            el = scm.find(tag)
            if el is not None and el.text and "${" not in el.text:
                raw = el.text.strip()
                # a parent POM's own repo (e.g. apache/maven-apache-parent) is not the child's repo
                if github_slug(raw) and not (depth and "parent" in github_slug(raw).lower()):
                    return raw, github_slug(raw), "own" if depth == 0 else f"parent+{depth}"
    par = root.find("parent")
    if par is not None and depth < 6:
        g, a, v = (par.findtext(t) for t in ("groupId", "artifactId", "version"))
        if g and a and v and "${" not in v:
            r2, s2, lvl = pom_repo(g, a, v, depth + 1)
            if r2 or s2:
                return r2, s2, lvl
    return raw, None, ("own" if depth == 0 else f"parent+{depth}") if raw else "no scm"


def canonical(slug):
    """GitHub's current full_name (follows renames/transfers), or None if gone."""
    if not slug:
        return None
    key = f"gh:{slug.lower()}"
    if key not in _cache:
        r = subprocess.run(["gh", "api", f"repos/{slug}", "--jq", ".full_name"], capture_output=True, text=True)
        _cache[key] = r.stdout.strip() if r.returncode == 0 else None
    return _cache[key]


def scorecard(slug):
    if not slug:
        return None
    d = get(f"https://api.securityscorecards.dev/projects/github.com/{slug}", as_json=True)
    return {"score": d["score"], "date": d["date"][:10], "stale": d["date"][:10] < "2026-09-17"} if d else None


def tags(slug):
    key = f"tags:{slug}"
    if key not in _cache:
        r = subprocess.run(["git", "ls-remote", "--tags", f"https://github.com/{slug}"],
                           capture_output=True, text=True, timeout=120)
        _cache[key] = [ln.split("refs/tags/")[1].removesuffix("^{}") for ln in r.stdout.splitlines() if "refs/tags/" in ln]
    return _cache[key]


def has_tag(slug, artifact, version):
    if not slug:
        return None
    v = re.escape(version)
    pat = re.compile(rf"(^|[-_/v]){v}$|^(rel/)?{re.escape(artifact)}[-_]{v}$", re.I)
    return any(pat.search(t) for t in tags(slug))


def deps_dev(name, version):
    q = urllib.parse.quote
    d = get(f"https://api.deps.dev/v3/systems/maven/packages/{q(name, safe='')}/versions/{q(version, safe='')}", as_json=True) or {}
    return d.get("publishedAt", "")[:10]


def main(pilot):
    data = json.loads((Path(pilot) / "results/study_results.json").read_text())
    rows = {}
    for r in data["roots"]:
        if r["system"] != "MAVEN":
            continue
        for x, root in [(r, None)] + [(d, r["name"]) for d in r["dependencies"]]:
            k = (x["name"], x["version"])
            row = rows.setdefault(k, {"name": x["name"], "version": x["version"], "pilot_repo": x["source_repo"],
                                      "pilot_score": x["scorecard_score"], "roots": []})
            row["roots"].append(root or "(root)")

    for i, row in enumerate(rows.values(), 1):
        print(f"[{i}/{len(rows)}] {row['name']}@{row['version']}", file=sys.stderr)
        g, a = row["name"].split(":")
        raw, slug, lvl = pom_repo(g, a, row["version"])
        pilot_slug = row["pilot_repo"].removeprefix("github.com/") if row["pilot_repo"] else None
        canon = canonical(slug or pilot_slug)
        row.update({
            "pom_scm": raw, "pom_repo": slug, "pom_level": lvl,
            "canonical": canon,
            "published": deps_dev(row["name"], row["version"]),
            "prerelease": bool(PRE.search(row["version"])),
            "sc_pilot_id": scorecard(pilot_slug),
            "sc_canonical": scorecard(canon),
            "sc_pom_name": scorecard(slug) if slug and canon and slug.lower() != canon.lower() else None,
            "tag_for_version": has_tag(canon, a, row["version"]) if canon else None,
        })
        if pilot_slug and slug and pilot_slug.lower() != slug.lower():
            row["note"] = "pom repo differs from deps.dev"

    OUT.mkdir(exist_ok=True)
    (OUT / "maven.json").write_text(json.dumps(list(rows.values()), indent=1))
    report(list(rows.values()))


def report(rows):
    L = [f"Maven package versions: {len(rows)}"]
    def cat(r):
        if not r["pilot_repo"] and not r["pom_repo"]:
            return "no GitHub repo in deps.dev or POM" + (f" (POM scm: {r['pom_scm']})" if r["pom_scm"] else "")
        if not r["pilot_repo"]:
            return "deps.dev has no repo, POM names one"
        if not r["canonical"]:
            return "repo gone"
        if r["pilot_score"] is None and r["sc_canonical"]:
            return "pilot has no score, canonical name has one"
        if r["pilot_score"] is None and r["sc_pom_name"]:
            return "pilot has no score, old repo name has one"
        return "ok" if r["pilot_score"] is not None else "no Scorecard under any name"
    from collections import defaultdict
    groups = defaultdict(list)
    for r in rows:
        groups[cat(r)].append(r)
    for c, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        L.append(f"\n## {c}: {len(rs)}")
        for r in rs:
            L.append(f"  {r['name']}@{r['version']} pilot={r['pilot_repo']} pom={r['pom_repo']}({r['pom_level']}) "
                     f"canon={r['canonical']} sc_pilot={r['pilot_score']} sc_canon={r['sc_canonical']} "
                     f"sc_oldname={r['sc_pom_name']} tag={r['tag_for_version']} pre={r['prerelease']} pub={r['published']}")
    L.append("\n## pre-release versions")
    L += [f"  {r['name']}@{r['version']} pub={r['published']} roots={r['roots']}" for r in rows if r["prerelease"]]
    L.append("\n## no tag for the version in the repo")
    L += [f"  {r['name']}@{r['version']} canon={r['canonical']}" for r in rows if r["tag_for_version"] is False]
    (OUT / "report.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1])
