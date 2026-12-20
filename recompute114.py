"""Recompute wg-bear#114's Maven summary with the repo/Scorecard corrections from maven114.py.

Same rules as the pilot's analyzer.py: a root is good at Scorecard >= 6, a dependency is weak below 6,
a dependency with no score is not weak.

Usage: python3 recompute114.py PILOT_DIR
"""

import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
GOOD = WEAK = 6.0

# Hand-checked: POM has no GitHub <scm> (none, or an old svn / inherited ${...} URL), GitHub mirror exists.
HAND = {
    "commons-io:commons-io": 7.8,                   # apache/commons-io
    "org.apache.kafka:kafka-clients": 6.0,          # apache/kafka
    "org.apache.hadoop:hadoop-client-api": 7.8,     # apache/hadoop
    "org.apache.hadoop:hadoop-client-runtime": 7.8,
    "org.apache.commons:commons-math3": 8.7,        # apache/commons-math
}
# Repo moved (square -> lysine-dev); Scorecard only has the old name.
OLD_NAME = {"com.squareup.okhttp3:okhttp": 7.0, "com.squareup.okio:okio": 6.8, "com.squareup.okio:okio-jvm": 6.8}


def main(pilot):
    data = json.loads((Path(pilot) / "results/study_results.json").read_text())
    check = {(r["name"], r["version"]): r for r in json.loads((HERE / "pilot114_check/maven.json").read_text())}

    def score(x, scen):
        c = check[(x["name"], x["version"])]
        s = x["scorecard_score"]
        if scen >= 1 and s is None:  # A: right casing, and the POM's repo where deps.dev has none
            s = (c["sc_canonical"] or {}).get("score", HAND.get(x["name"]))
        if scen >= 2 and s is None:  # B: A + old name of a moved repo
            s = OLD_NAME.get(x["name"])
        if scen >= 3 and c["sc_canonical"] and c["sc_canonical"]["stale"]:  # C: B + results older than 90 days as no data
            s = None
        return s

    print("depth of Maven deps:", Counter(d["depth"] for r in data["roots"] if r["system"] == "MAVEN" for d in r["dependencies"]))
    for scen, label in enumerate(["pilot as published", "A: casing + POM repo", "B: A + moved repo old name",
                                  "C: B + stale (>90d) as no data"]):
        good = good_weak = scored = weak = deps = 0
        roots = []
        for r in data["roots"]:
            if r["system"] != "MAVEN":
                continue
            rs = score(r, scen)
            ds = [score(d, scen) for d in r["dependencies"]]
            deps += len(ds)
            scored += sum(s is not None for s in ds)
            weak += sum(s is not None and s < WEAK for s in ds)
            if rs is not None and rs >= GOOD:
                good += 1
                if any(s is not None and s < WEAK for s in ds):
                    good_weak += 1
                    roots.append(r["name"].split(":")[1])
        print(f"{label}: good roots {good}/9, with weak dep {good_weak}; deps scored {scored}/{deps}, weak {weak}; {roots}")


if __name__ == "__main__":
    main(sys.argv[1])
