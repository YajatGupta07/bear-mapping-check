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

## crates.io (2026-12-14)
716 Cargo package versions from the same #69 sample (700 with a mapped repo). Each crate's
`Cargo.toml` and `.cargo_vcs_info.json` (published commit + path in repo) are read from the
`.crate` file in memory. deps.dev has no attested repo links for any of them.

verify.py: 658/700 verified at the published commit, 25 only at HEAD (crate shipped without
`.cargo_vcs_info.json`), 12 published commit not in the linked repo (2 are a false positive:
bluejekyll/trust-dns now redirects to hickory-dns, which has the commit), 4 not found
(kernel32-sys, winapi-build, ws2_32-sys: old winapi 0.2 subcrates; time-macros-impl), 1 plausible.
Mapping: 76 case-only differences, 23 renamed repos, 61 Scorecard results recovered by the right casing.

**Cargo-specific: deps.dev gives an old crate version the crate's current repo.** For 46 versions
the repo deps.dev reports differs from the one that version's own `Cargo.toml` declares. 33 are
renames GitHub redirects. 13 are a different repo (hand-checked by finding the published commit):
- sha1@0.6.1: published from mitsuhiko/sha1-smol (commit d26382ea there, not in RustCrypto/hashes);
  deps.dev and #69 use RustCrypto/hashes (5.0). The crate name later moved to another project.
  The repo that produced it scores 2.9.
- regex-automata@0.1.10: from BurntSushi/regex-automata (2.8), mapped to rust-lang/regex (5.9).
- rand_hc@0.2.0, rand_pcg@0.3.1: from rust-random/rand (6.0), mapped to rust-random/rngs (4.4).
- rand_core 0.5.1/0.6.4/0.9.5: declare rust-random/rand (6.0), mapped to rust-random/rand_core.
- criterion 0.3.6/0.4.0/0.5.1, criterion-plot 0.4.5/0.5.0: declare bheisler/criterion.rs (3.6),
  mapped to criterion-rs/criterion.rs (no Scorecard result, so #69 had no data).
- hermit-abi@0.1.19: declares hermitcore/libhermit-rs (now hermit-os/kernel), mapped to hermit-os/hermit-rs.

npm and PyPI showed no such version-level disagreement (0 and 1).

Effect on question 2 (rerun.py, now including these 13): Cargo has only 2 well-scored roots and
its shares do not change (worst case C adds 1 at t<1, t<2). Per dependency the weak flags do move:
at t<4 sha1, regex-automata and the criterion crates become weak; at t<5 rand_hc and rand_pcg stop
being weak.

## Root packages (roots_check.py, 2026-12-15)
The 140 roots in #69's roots.csv (44 Cargo, 47 npm, 49 PyPI) through the same check.
137 have a mapped repo: 71 verified at the published commit, 55 match at HEAD only (all PyPI and
crates/packages without a published commit), 3 match elsewhere in the repo, 3 plausible
(typescript, pyyaml, opencv-python: name only in build files), 2 not found (babel-core 6.26.3,
babel-cli 6.26.0: Babel 6, removed from babel/babel). Hand-checked:
- typescript@7.0.2: built from microsoft/typescript-go (see above); the only root whose fix
  changes the well-scored set.
- prettier@3.9.10 (6.0) and eslint-config-prettier@9.1.2 (4.5): npm `gitHead` is not in the repo
  (prettier's 3.9.10 tag points to 1172b82c, the published gitHead is bd676aae). The release was
  made from a commit that was never pushed, so `gitHead` alone cannot always pin a release.
- bincode@3.0.0: a tombstone release (README says development ceased; lib.rs is only a compile
  error), repo archived. #69 picks the latest version with a graph, so this root measures a crate
  with no code. It had no Scorecard result in #69, so it was not in the well-scored set.
- criterion@0.5.1: own Cargo.toml says bheisler/criterion.rs (3.6), deps.dev says
  criterion-rs/criterion.rs (no result). Below 7 either way.
- failure@0.1.8 (2.8): deprecated crate, published commit not in rust-lang-nursery/failure.

Effect on question 2: none beyond typescript, because every other flagged root scores below 7 or
has no result under either mapping.
