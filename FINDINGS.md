# Package -> repository mapping: pilot findings (2026-12-12)

Sample: npm + PyPI rows of bhuvan-somisetty/scorecard-thresholds-check@a4d2853 (#69):
1,277 npm + 135 PyPI package versions, 776 GitHub repos. All responses cached in cache/.

## Confirmed (hand-checked against live APIs)
1. Scorecard API is case-sensitive, keyed by the casing it indexed (not always GitHub's canonical casing).
   deps.dev returns lowercase repo ids. A lowercase lookup:
   - 404s for 108 package versions (104 npm, 4 PyPI) that have a fresh result under the registry's casing;
   - silently returns a stale 2022-08-15 record for 9 (7 npm, 2 PyPI), 8 with a different score:
     tslib 5.5 vs 8.1, tsyringe 7.2 vs 5.6, buffer-from 4.8 vs 2, isort 4.5 vs 5.8.
   GitHub canonical name does not always fix it (microsoft/tslib is canonical, still stale).
   Fix that worked: use the owner/repo casing from the registry's repository URL.
   #69 already corrected this in its own pipeline (its scores match the fresh ones).
2. deps.dev can list several SOURCE_REPO entries; 337/1,412 have an attested one. 4 disagree:
   - virtualenv: first entry is the Funding link github.com/sponsors/gaborbernat (unverified);
     attested is pypa/virtualenv. #69 used the funding link.
   - numpy, scipy, matplotlib: unverified = main repo, attested = numpy-release etc. Which repo
     Scorecard should judge (code vs release) is an open design choice.
3. Renamed/moved repos: 65 package versions map to an old name GitHub redirects. Scorecard still
   answers for 60 old names; 12 of those are older than the new name's result.
4. Repos gone from GitHub: 7 (6 substack/* and paulmillr/async-each npm, plus the virtualenv funding link).
5. Forks: 12 mapped repos are forks; spot checks look legitimate (eslint-community took over).
6. Shared repos: 685/1,412 package versions sit on 132 shared repos (babel/babel 181). Known, see #65.
7. 1,075/1,412 links rest only on unverified registry metadata (nobody checked the repo contains the package).

## Repo-contains-package check (verify.py, 2026-12-14)
For each mapped package version: read the name in the linked repo's manifest (npm: <directory>/package.json
at the published gitHead, else HEAD; PyPI: pyproject.toml / setup.cfg / setup.py at HEAD), search the
repo tree if the expected spot holds another package, and check the published gitHead exists in the repo.

| outcome | npm | PyPI |
|---|---|---|
| verified at the published commit | 905 | 0 (PyPI has no gitHead) |
| name found at HEAD only | 224 | 110 |
| name only mentioned in build files | 0 | 2 |
| package not found in linked repo | 109 | 0 |
| published commit not in linked repo | 24 | 0 |
| repo unavailable | 6 | 1 |

Control: 22 of 274 attested npm links also fail. All 22 are packages generated at publish time
(platform binaries, undici-types, @tsconfig/*) or removed from main, so "not found" is not "wrong".

The 109 not found, hand-classified: 52 Babel 6 (EOL, removed from babel/babel but still scored as
babel/babel), 33 platform binaries built at publish, 12 Babel 7 plugins removed from main, 7 generated
(tsconfig, undici-types, lodash per-method, DefinitelyTyped), 5 other:
- @xtuc/long: republished under another account (sole maintainer xtuc) from dcodeIO/long.js code.
- @bcoe/v8-coverage: published by bcoe, links demurgos/v8-coverage.
- natural-compare: links litejs/natural-compare-lite, a different package.
- @keyv/serialize, js-tokens: still to check.

Published commit not in linked repo (24):
- **typescript@7.0.2 and its 20 @typescript/typescript-<platform> binaries**: gitHead 2bd066d8 is in
  microsoft/typescript-go, not microsoft/TypeScript (hand-checked). typescript-go has no public Scorecard
  result (404); every pipeline credits these with microsoft/TypeScript's 7.3. typescript is npm's #1
  root in the #69 sample. (The root itself is in roots.csv, not checked by verify.py; checked by hand.)
- bonjour-service, collection-visit, lines-and-columns, snapdragon: the name matches at HEAD, but the
  published commit is not in the repo's history (unpushed or rewritten).

## Not done
- Roots (roots.csv) are not run through verify.py; only typescript checked by hand.
- Recompute #69's question-2 shares with corrected mappings.
- crates.io not covered.

## Question 2 rerun (rerun.py, 2026-12-14)
rerun.py rebuilds #69's "Overall score < t" table from its published CSVs (matches results.csv on all
36 rows), then applies the corrections above. #69 already uses deps.dev casing and treats results
older than 90 days as no data, so the case/stale findings do not change its numbers.

Corrections touch 80 unique package versions (99 dependency rows; #69 had a score for 97 of them,
2.0 to 7.3) under 4 well-scored roots: typescript, @typescript-eslint/eslint-plugin, webpack, tox.

| scenario | ALL t<4 | ALL t<8 | npm t<1 | npm t<2 |
|---|---|---|---|---|
| #69 as published | 10/29 | 19/29 | 0/10 | 2/10 |
| A: wrong repos fixed (typescript-go, virtualenv, republished) | 10/28 | 18/28 | 0/9 | 2/9 |
| B: A + code-absent (Babel 6, commit not in repo) as no data | 10/28 | 18/28 | 0/9 | 2/9 |
| C: A + code-absent as weak (worst case) | 10/28 | 18/28 | 2/9 | 3/9 |

Full table: rerun_q2.csv. Result: the headline shares barely move. The one structural change is
that typescript leaves the well-scored set (typescript-go has no Scorecard), and it was only flagged
at t >= 8 because its own platform binaries carried its 7.3. "Any weak dependency" saturates on big
trees, so mapping errors matter more for per-dependency numbers (coverage, which repo is blamed)
than for this root-level share.
