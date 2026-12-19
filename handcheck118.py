"""Hand-check helper for the 21 Cargo versions whose published commit is not in the linked repo.

For each: published sha1 and path (.cargo_vcs_info.json), repository declared in that version's
Cargo.toml, whether GitHub knows the commit in the linked and declared repos (live), tags in the
linked repo that name the version and the commit they point to, and GitHub commit search by hash.
Writes pilot118_check/handcheck.json; classification is done by hand from it.
"""
import json, os, re, subprocess
import collect

HERE = collect.HERE


def gh(path):
    p = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"message": p.stderr.strip()[:200]}


def commit_in(slug, sha):
    r = gh(f"repos/{slug}/commits/{sha}")
    if "sha" in r:
        return {"found": True, "date": r["commit"]["committer"]["date"], "msg": r["commit"]["message"].splitlines()[0][:80]}
    return {"found": False, "why": r.get("message", "")[:80]}


def tags_for(slug, version):
    p = subprocess.run(["git", "ls-remote", "--tags", f"https://github.com/{slug}"], capture_output=True, text=True, timeout=120)
    tags = {}
    for line in p.stdout.splitlines():
        sha, ref = line.split("\t")
        tag = ref.removeprefix("refs/tags/")
        peeled = tag.endswith("^{}")
        tag = tag.removesuffix("^{}")
        if re.search(r"(^|[^0-9.])" + re.escape(version) + r"$", tag):
            if peeled or tag not in tags:
                tags[tag] = sha
    return tags


r = json.load(open(os.path.join(HERE, "pilot118_check", "results.json")))
flagged = [x for x in r if x["system"] == "CARGO" and "not in repo" in x["outcome"]]
out = []
for x in flagged:
    meta = collect.crate_meta(x["name"], x["version"])["body"] or {}
    vcs = meta.get("vcs") or {}
    sha = (vcs.get("git") or {}).get("sha1")
    declared = meta.get("repository") or ""
    dslug = re.sub(r"^https?://(www\.)?github\.com/", "", declared).removesuffix(".git").strip("/")
    row = {"crate": f'{x["name"]}@{x["version"]}', "linked": x["canon"], "declared": declared,
           "sha": sha, "path_in_vcs": vcs.get("path_in_vcs"), "dirty": (vcs.get("git") or {}).get("dirty"),
           "in_linked": commit_in(x["canon"], sha)}
    if "github.com" in declared and dslug.lower() != x["canon"].lower():
        row["in_declared"] = commit_in(dslug, sha)
    row["tags"] = tags_for(x["canon"], x["version"])
    s = gh(f"search/commits?q=hash:{sha}")
    row["search"] = [i["repository"]["full_name"] for i in s.get("items", [])][:5]
    out.append(row)
    print(json.dumps(row))
json.dump(out, open(os.path.join(HERE, "pilot118_check", "handcheck.json"), "w"), indent=1)
