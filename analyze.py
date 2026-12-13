"""Measure package -> repository mapping problems from the cache collect.py filled. Offline."""

import collections
import csv
import json
import os
import re

import collect

HERE = collect.HERE
GH_RE = re.compile(r"github\.com[/:]([^/\s#?]+)/([^/\s#?]+)", re.I)


def gh_slug(url):
    """owner/repo from a GitHub URL in any common form, lowercased; None if not GitHub."""
    if not url:
        return None
    url = url.strip()
    m = re.fullmatch(r"(?:github:)?([\w.-]+)/([\w.-]+)", url)  # npm shorthand "owner/repo"
    if m and "://" not in url:
        o, r = m.groups()
    else:
        m = GH_RE.search(url)
        if not m:
            return None
        o, r = m.groups()
    r = re.sub(r"\.git$", "", r)
    return f"{o}/{r}".lower()


def declared(system, body):
    """(slug, npm directory) declared by the registry for this version."""
    if not body:
        return None, None
    if system == "CARGO":
        return gh_slug(body.get("repository")), ((body.get("vcs") or {}).get("path_in_vcs") or None)
    if system == "NPM":
        repo = body.get("repository")
        if isinstance(repo, dict):
            return gh_slug(repo.get("url")), repo.get("directory")
        return gh_slug(repo), None
    info = body.get("info") or {}
    urls = list((info.get("project_urls") or {}).items())
    # Prefer source-like keys, then anything on GitHub, then home_page.
    urls.sort(key=lambda kv: 0 if re.search(r"source|repo|code|github", kv[0], re.I) else 1)
    for _, u in urls + [("home_page", info.get("home_page"))]:
        s = gh_slug(u)
        if s:
            return s, None
    return None, None


def depsdev_repo(body):
    for p in (body or {}).get("relatedProjects", []):
        if p.get("relationType") == "SOURCE_REPO":
            pid = p["projectKey"]["id"]
            return (pid.removeprefix("github.com/") if pid.startswith("github.com/") else pid), p.get(
                "relationProvenance"
            )
    return None, None


def sc_entry(slug):
    e = collect.scorecard(slug)
    b = e["body"] or {}
    return e["status"], b.get("score"), (b.get("date") or "")[:10]


def main():
    rows = list(csv.DictReader(open(os.path.join(HERE, "upstream69", "dependencies.csv"))))
    rows = [r for r in rows if r["system"] in collect.SYSTEMS]
    pkgs = sorted({(r["system"], r["name"], r["version"], r["repo"]) for r in rows})
    out = collections.Counter()
    per_pkg = {}
    examples = collections.defaultdict(list)

    for system, name, version, repo69 in pkgs:
        k = (system, name, version)
        dd, prov = depsdev_repo(collect.depsdev(system, name, version)["body"])
        reg_e = collect.registry(system, name, version)
        decl, directory = declared(system, reg_e["body"])
        mapped = repo69.removeprefix("github.com/") if repo69 else None
        out[f"{system} total"] += 1
        out[f"{system} provenance={prov}"] += 1
        if mapped and dd and dd.lower() != mapped:
            out[f"{system} 69-repo differs from deps.dev now"] += 1
        if not mapped:
            out[f"{system} no repo mapped"] += 1
            if decl:
                out[f"{system} no repo mapped, registry declares one"] += 1
                examples["unmapped_but_declared"].append(f"{system} {name}@{version} -> {decl}")
        elif decl is None:
            out[f"{system} registry declares no GitHub repo"] += 1
        elif decl != mapped:
            out[f"{system} registry repo != mapped repo"] += 1
            examples["registry_differs"].append(f"{system} {name}@{version}: deps.dev {mapped} / registry {decl}")
        if directory:
            out[f"{system} npm repository.directory set (monorepo package)"] += 1

        rec = {"mapped": mapped, "declared": decl, "score69": rows_score(rows, k)}
        if mapped:
            g = collect.github_repo(mapped)
            canon = ((g["body"] or {}).get("full_name") or "") if g["status"] == 200 else None
            rec["gh_status"], rec["canon"] = g["status"], canon
            if g["status"] == 404:
                out[f"{system} repo missing on GitHub (404)"] += 1
                examples["gh_404"].append(f"{system} {name}@{version} -> {mapped}")
            elif canon:
                b = g["body"]
                if canon.lower() != mapped:
                    out[f"{system} repo renamed/moved (GitHub redirects)"] += 1
                    examples["renamed"].append(f"{system} {name}: {mapped} -> {canon}")
                elif canon != mapped:
                    out[f"{system} canonical name differs only in case"] += 1
                if b.get("fork"):
                    out[f"{system} mapped repo is a fork"] += 1
                    examples["fork"].append(f"{system} {name} -> {canon} (fork of {(b.get('parent') or {}).get('full_name')})")
                if b.get("archived"):
                    out[f"{system} mapped repo archived"] += 1
            s_m = sc_entry(mapped)
            s_c = sc_entry(canon) if canon else (None, None, "")
            rec["sc_mapped"], rec["sc_canon"] = s_m, s_c
            if s_m[0] == 200:
                out[f"{system} scorecard found by mapped name"] += 1
            if s_c[0] == 200:
                out[f"{system} scorecard found by canonical name"] += 1
            if s_m[0] != 200 and s_c[0] == 200:
                out[f"{system} scorecard RECOVERED via canonical name"] += 1
                examples["recovered"].append(f"{system} {name}: {mapped} 404 -> {canon} {s_c[1]} ({s_c[2]})")
            if s_m[0] == 200 and s_c[0] == 200 and (s_m[1], s_m[2]) != (s_c[1], s_c[2]):
                out[f"{system} scorecard differs: mapped vs canonical"] += 1
                examples["differs"].append(f"{system} {name}: {mapped} {s_m[1]} ({s_m[2]}) vs {canon} {s_c[1]} ({s_c[2]})")
        per_pkg[k] = rec

    shared = collections.Counter(r["mapped"] for r in per_pkg.values() if r["mapped"])
    out["repos backing >1 package version"] = sum(1 for c in shared.values() if c > 1)
    out["package versions on a shared repo"] = sum(c for c in shared.values() if c > 1)

    for k in sorted(out):
        print(f"{out[k]:6d}  {k}")
    print("\nTop shared repos:", shared.most_common(6))
    for cat, ex in examples.items():
        print(f"\n## {cat} ({len(ex)})")
        for line in ex[:8]:
            print("  ", line)
    json.dump(
        {"|".join(k): v for k, v in per_pkg.items()},
        open(os.path.join(HERE, "per_package.json"), "w"),
        indent=1,
        default=list,
    )


_score_idx = None


def rows_score(rows, k):
    global _score_idx
    if _score_idx is None:
        _score_idx = {(r["system"], r["name"], r["version"]): r["score"] for r in rows}
    return _score_idx.get(k)


if __name__ == "__main__":
    main()
