"""Collect evidence on package -> repository mapping accuracy.

Input: upstream69/dependencies.csv (bhuvan-somisetty/scorecard-thresholds-check@a4d2853).
For each npm/PyPI package version: the repo deps.dev reports, the repo the registry declares.
For each mapped repo: GitHub's canonical name (renames, case, forks, archived, missing) and the
Scorecard API result looked up by the mapped name and by the canonical name.
Every response is cached under cache/ so a rerun is offline and reproducible.
"""

import csv
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import tomllib
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
SYSTEMS = {"NPM", "PYPI", "CARGO"}
# Which sample to run on, and where its outputs go: default is #69's; BEAR_SAMPLE=sample2 for the banded one.
SAMPLE = os.environ.get("BEAR_SAMPLE", "upstream69")
OUT = os.path.join(HERE, "" if SAMPLE == "upstream69" else SAMPLE)


def out(name):
    return os.path.join(OUT, name)


def cached(key, fetch):
    path = os.path.join(CACHE, hashlib.sha256(key.encode()).hexdigest() + ".json")
    if os.path.exists(path):
        with open(path) as f:
            entry = json.load(f)
        # Retry transient failures; keep definitive answers (2xx, 404 and other 4xx).
        if not (entry["status"] is None or entry["status"] == 429 or entry["status"] >= 500):
            return entry
    entry = {"key": key, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **fetch()}
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "w") as f:
        json.dump(entry, f)
    os.replace(tmp, path)  # atomic: a concurrent reader never sees a half-written file
    return entry


def http_get(url, timeout=30):
    def fetch():
        req = urllib.request.Request(url, headers={"User-Agent": "bear-mapping-study"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return {"status": r.status, "final_url": r.geturl(), "body": json.loads(r.read() or b"null")}
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    time.sleep(2 * (attempt + 1))
                    continue
                return {"status": e.code, "final_url": url, "body": None}
            except Exception as e:  # network error: report as transient
                last = repr(e)
                time.sleep(2 * (attempt + 1))
        return {"status": None, "final_url": url, "body": None, "error": locals().get("last", "retries exhausted")}

    return cached("GET " + url, fetch)


def github_repo(owner_repo):
    def fetch():
        p = subprocess.run(["gh", "api", f"repos/{owner_repo}"], capture_output=True, text=True)
        if p.returncode == 0:
            return {"status": 200, "body": json.loads(p.stdout)}
        status = 404 if "Not Found" in p.stderr else (451 if "blocked" in p.stderr.lower() else None)
        return {"status": status, "body": None, "error": p.stderr.strip()[:300]}

    return cached("GH " + owner_repo, fetch)


def q(s):
    return urllib.parse.quote(s, safe="")


def depsdev(system, name, version):
    return http_get(f"https://api.deps.dev/v3/systems/{system.lower()}/packages/{q(name)}/versions/{q(version)}")


def crate_meta(name, version):
    """repository and published commit of a crate, read from its .crate file in memory (never extracted).

    Body: {"repository": str|None, "vcs": {"git": {"sha1": ...}, "path_in_vcs": ...}|None}.
    """
    url = f"https://static.crates.io/crates/{q(name)}/{q(name)}-{q(version)}.crate"

    def fetch():
        want = {f"{name}-{version}/.cargo_vcs_info.json", f"{name}-{version}/Cargo.toml"}
        got = {}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bear-mapping-study"})
            with urllib.request.urlopen(req, timeout=60) as r, tarfile.open(fileobj=r, mode="r|gz") as tar:
                for m in tar:
                    if m.name in want and m.isfile() and m.size < 1_000_000:
                        got[m.name.rsplit("/", 1)[1]] = tar.extractfile(m).read().decode("utf-8", "replace")
                        if len(got) == 2:
                            break
        except urllib.error.HTTPError as e:
            return {"status": e.code if e.code < 500 and e.code != 429 else None, "body": None}
        except Exception as e:
            return {"status": None, "body": None, "error": repr(e)}
        try:
            pkg = tomllib.loads(got.get("Cargo.toml", "")).get("package", {})
        except tomllib.TOMLDecodeError:
            pkg = {}
        vcs = json.loads(got[".cargo_vcs_info.json"]) if ".cargo_vcs_info.json" in got else None
        return {"status": 200, "body": {"name": pkg.get("name"), "repository": pkg.get("repository"), "vcs": vcs}}

    return cached("CRATE " + url, fetch)


def registry(system, name, version):
    if system == "CARGO":
        return crate_meta(name, version)
    if system == "NPM":
        return http_get(f"https://registry.npmjs.org/{q(name).replace('%40', '@')}/{q(version)}")
    return http_get(f"https://pypi.org/pypi/{q(name)}/{q(version)}/json")


def scorecard(owner_repo):
    return http_get(f"https://api.securityscorecards.dev/projects/github.com/{owner_repo}")


def main():
    rows = list(csv.DictReader(open(os.path.join(HERE, SAMPLE, "dependencies.csv"))))
    pkgs = sorted({(r["system"], r["name"], r["version"], r["repo"]) for r in rows if r["system"] in SYSTEMS})
    os.makedirs(CACHE, exist_ok=True)
    print(f"{len(pkgs)} package versions", file=sys.stderr)

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda p: (depsdev(*p[:3]), registry(*p[:3])), pkgs))
        repos = sorted({p[3].removeprefix("github.com/") for p in pkgs if p[3].startswith("github.com/")})
        print(f"{len(repos)} github repos", file=sys.stderr)
        gh = dict(zip(repos, ex.map(github_repo, repos)))
        canon = {r: (g["body"] or {}).get("full_name") for r, g in gh.items()}
        lookups = set(repos) | {c for c in canon.values() if c}
        list(ex.map(scorecard, sorted(lookups)))
    print("done", file=sys.stderr)


if __name__ == "__main__":
    main()
