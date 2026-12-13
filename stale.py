"""How many Scorecard lookups by the deps.dev (lowercase) name hit a stale record, and does the
registry's original-case repo URL find a fresh one? Fetches through collect's cache."""
import collections, json, re
from concurrent.futures import ThreadPoolExecutor
import collect, analyze

STALE = "2022-08-15"  # date of the old bulk records wrong-case lookups return

def raw_slug(system, body):
    """Registry-declared owner/repo with its original case."""
    if not body: return None
    if system == "CARGO":
        u = body.get("repository")
    elif system == "NPM":
        r = body.get("repository"); u = r.get("url") if isinstance(r, dict) else r
    else:
        urls = (body.get("info") or {}).get("project_urls") or {}
        u = next((v for k, v in urls.items() if re.search(r"source|repo|code", k, re.I) and "github.com" in v), None)
    s = analyze.gh_slug(u)
    if not s or not u: return None
    m = re.search(re.escape(s.split("/")[0]) + "/" + re.escape(s.split("/")[1]), u, re.I)
    return m.group(0) if m else None

d = json.load(open("per_package.json"))
items = []
for k, v in d.items():
    if not v.get("mapped"): continue
    system, name, version = k.split("|")
    items.append((system, name, version, v, raw_slug(system, collect.registry(system, name, version)["body"])))
with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(lambda it: analyze.sc_entry(it[4]) if it[4] and it[4] != it[3]["mapped"] else None, items))
c = collections.Counter(); ex_ = []
for (system, name, version, v, raw), r in zip(items, res):
    m = v["sc_mapped"]
    c[f"{system} lookups"] += 1
    if m[0] == 200 and m[2] == STALE:
        c[f"{system} lowercase lookup returned stale {STALE} record"] += 1
        if r and r[0] == 200 and r[2] > STALE:
            c[f"{system}   registry-case lookup found fresh record"] += 1
            if r[1] != m[1]: c[f"{system}   ...with a different score"] += 1; ex_.append((name, v["mapped"], m[1], raw, r[1], r[2], v["score69"]))
    if m[0] == 404 and r and r[0] == 200:
        c[f"{system} lowercase 404, registry-case found"] += 1
best = {}
for (system, name, version, v, raw), r in zip(items, res):
    cands = [x for x in (v["sc_mapped"], v["sc_canon"], r) if x and x[0] == 200]
    best[v["mapped"]] = max(cands, key=lambda x: x[2]) if cands else None
for k in sorted(c): print(f"{c[k]:5d}  {k}")
print("examples (pkg, lower, stale score, registry case, fresh score, date, #69 score):")
for e in ex_[:12]: print("  ", e)
