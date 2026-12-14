"""For packages verify.py could not find in their linked repo, ask GitHub code search whether the
exact package name appears anywhere in that repo. Code search allows ~10 requests a minute."""
import json
import os
import subprocess
import sys
import time

import collect

sample = sys.argv[1] if len(sys.argv) > 1 else "sample2"
res = json.load(open(os.path.join(collect.HERE, sample, "verify_results.json")))
per = json.load(open(os.path.join(collect.HERE, sample, "per_package.json")))
out = {}
for key, outcome, _ in res:
    if not outcome.startswith("no match") and "not in repo" not in outcome:
        continue
    name = key.split("|")[1]
    slug = per[key].get("canon") or per[key]["mapped"]

    def fetch():
        time.sleep(7)
        p = subprocess.run(["gh", "api", "-X", "GET", "search/code", "-f", f'q="{name}" repo:{slug}',
                            "--jq", "[.total_count, [.items[:3][].path]]"], capture_output=True, text=True)
        if p.returncode:
            return {"status": None, "body": None, "error": p.stderr[:200]}
        return {"status": 200, "body": json.loads(p.stdout)}

    e = collect.cached(f"CODESEARCH {slug} {name}", fetch)
    out[key] = {"repo": slug, "outcome": outcome, "hits": e["body"]}
    print(key, slug, e["body"], flush=True)
json.dump(out, open(os.path.join(collect.HERE, sample, "notfound_search.json"), "w"), indent=1)
