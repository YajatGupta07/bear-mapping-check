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

## Second sample: popularity bands (build_sample2.py, 2026-12-15)
To see whether the error rates hold outside the most popular packages: 900 packages (latest
version), 100 per band per ecosystem, from packages.ecosyste.ms ranked by dependent packages.
Bands by rank: high 1-1,000, medium 1,001-20,000, tail 20,001-100,000. Seed 2027; 10 random pages
of 1,000 per band, 10 packages per page (a cluster sample). Repo = deps.dev SOURCE_REPO, as in #69.
Per-band counts out of 100 (sample2/bands.csv):

| ecosystem | band | no GitHub repo mapped | repo gone (404) | repo renamed | Scorecard by lowercase id | Scorecard only via right casing | verified at published commit | published commit not in repo | package not found in repo |
|---|---|---|---|---|---|---|---|---|---|
| NPM | high | 15 | 7 | 2 | 58 | 1 | 57 | 1 | 10 |
| NPM | medium | 28 | 8 | 2 | 44 | 6 | 47 | 3 | 4 |
| NPM | tail | 17 | 5 | 6 | 45 | 9 | 47 | 3 | 8 |
| PYPI | high | 9 | 0 | 2 | 65 | 8 | 0 | 0 | 7 |
| PYPI | medium | 15 | 1 | 7 | 30 | 10 | 0 | 0 | 9 |
| PYPI | tail | 36 | 5 | 1 | 17 | 9 | 0 | 0 | 10 |
| CARGO | high | 2 | 0 | 3 | 62 | 11 | 93 | 2 | 1 |
| CARGO | medium | 5 | 10 | 6 | 15 | 5 | 75 | 2 | 2 |
| CARGO | tail | 12 | 5 | 4 | 7 | 0 | 77 | 1 | 1 |

- Scorecard coverage falls with popularity (PyPI 65 -> 30 -> 17, Cargo 62 -> 15 -> 7 by lowercase id),
  and the right casing recovers more in the lower bands (up to 11 per 100).
- npm "verified at published commit" is lower than in #69 (47-57 vs 71%) because many packages
  have no repo at all (15-28 per 100).
- No version-level Cargo repo mismatches here: the sample uses latest versions, consistent with
  that problem affecting old versions only.
- Linked repo gone: 41 packages. For 17 of them the owner account does not exist either (5 more in
  the #69 sample). GitHub retires some names, but where it does not, anyone could register the
  account and create the repo that tools then score for that package. The list is kept out of this
  repository on purpose.

**Packages not found in their linked repo (64), classified by hand** (sample2/notfound_classes.py,
with GitHub code search in sample2/notfound_search.json):
- 20 built or generated by tooling (OCA Odoo add-ons, typeshed stubs, opencv variants, pycryptodomex, ...)
- 11 in monorepos or files the checker did not reach (checker false negatives)
- 15 old, removed or deprecated names (Babel 6, gcloud, crypto -> npm/deprecate-holder, ...)
- 7 republished by another account that kept the original repo link, so they inherit its Scorecard:
  @dulcetjs/webpack (published by nkduy, links webpack/webpack, copies webpack's description),
  clone-agave-reserved-account-keys (owner jupnet-bot, links anza-xyz/agave), unrest_tmp_synom
  (owner rozaliev, links dtolnay/syn), and others
- 4 spam-like, 7 unexplained

**Dependent counts are inflated by packages that depend on each other** (inflated.py, npm only).
Packages with fewer weekly downloads (2026-12-07..13) than dependent packages:
- high    23/100
- medium  17/100
- tail    11/100
Example: db73 has 37,981 dependent packages and 32 downloads that week. So sampling the "top N
by dependents" (one option in #44) pulls in these packages, about a quarter of npm's top band here.

## wg-bear#118 pilot data (check118.py, 2026-12-18)

Input: nishantharkut/scorecard-inherited-risk-pilot at e80892f, snapshots
`2026-12-17-npm-pypi-top5000` and `2026-12-17-cargo-top5000-lock`. Links checked: dependencies of
roots whose own repo scores 7 or more (npm/PyPI one link per package and repo, newest version;
Cargo one per version). recompute118.py reproduces #118's medians first: npm 65% (47 roots),
PyPI 17% (76), Cargo 53% (44). The non-lock Cargo snapshot gives 50% over 23 roots, so the
headline Cargo figure comes from the lock snapshot.

| ecosystem | match | elsewhere in repo | no match | plausible | unavailable |
|---|---|---|---|---|---|
| NPM | 2123 | 303 | 338 | 12 | 18 |
| PYPI | 625 | 120 | 85 | 28 | 2 |
| CARGO | 1608 | 120 | 7 | 0 | 3 |

**Most "no match" results are not wrong links** (triage118.py, pilot118_check/left.json):
- 129 npm links are bundled path names (`npm>12.2.3>tar`), see below.
- 208 npm, 81 PyPI and 6 Cargo packages declare the same repo themselves (monorepos past the
  300-manifest limit, generated binding packages, removed packages).
- Left after that, wrong repo: 3 PyPI packages, `microsoft-kiota-abstractions`,
  `-authentication-azure` and `-http`, linked to `microsoft/kiota` instead of
  `microsoft/kiota-python`. Removing them leaves both medians unchanged (one PyPI root moves).
- Not counted as wrong: wasm-bindgen (same repo via redirect), tbb (org move), client-only ->
  facebook/react (no repo declared, unclear).
- #118 already retries Scorecard with the canonical GitHub name (`scored_via_canonical_name`,
  1,042 repos), so the casing problem from #101 is handled there.

**Cargo version-level mismatch shows up again.** For 21 crate versions the published commit is not
in the linked repo, e.g. `sha1@0.6.1` (published from mitsuhiko/sha1-smol, linked to
RustCrypto/hashes) and `regex-automata@0.1.10`. Full list: bevy-glsl-to-spirv, bit-set, bitvec,
console_error_panic_hook, ctor, ctr, directories, funty, hex_lit, hyper-timeout, radium,
rand_hc 0.2.0, rand_pcg 0.9.0, regex-automata 0.1.10, rustc-hash, scoped-env, secp256k1,
sha1 0.6.1, spirv-types, spirv_headers, strip-ansi-escapes.

Hand-checked 2026-12-19 (handcheck118.py writes pilot118_check/handcheck.json: published sha1,
declared repo, GitHub commit lookup in the linked and declared repos, version tags, commit search;
then release commits and Cargo.toml history read by hand). GitHub does not know any of the 21
commits in the linked repo's fork network. None is plain rewritten history:
- **Different project under the same name (1):** `sha1@0.6.1` is mitsuhiko's shim over sha1_smol,
  published from mitsuhiko/sha1-smol (commit found there). The name later went to RustCrypto, so the
  link scores a different project's repo for this version.
- **Published from an older repo, code moved later without that history (6):** `ctr@0.6.0`
  (RustCrypto/stream-ciphers, now block-modes), `funty@2.0.0` and `radium@0.7.0` (own repos, now
  in ferrilab/ferrilab), `rand_hc@0.2.0` and `rand_pcg@0.9.0` (rust-random/rand, now rngs),
  `regex-automata@0.1.10` (BurntSushi/regex-automata, now in rust-lang/regex). Each commit is in the
  repo the version's own Cargo.toml declares. Same project, current home: link defensible.
- **Release commit is in the linked repo under another hash (6):** bit-set 0.5.3, hyper-timeout
  0.5.2, directories 6.0.0, spirv_headers 1.5.0 (same-day "v0.5.3 release" / "Release 0.5.2" /
  "Release 6.0.0" / "Bump version number" commits that set the version), spirv-types
  0.4.0-alpha.14 (squash-merged PR #905, tag v0.4.0-alpha.14), rustc-hash 1.1.0 (bump committed six
  months after publishing, "already published"). Published from a local commit that was amended
  or squashed before push. Link correct.
- **Published version never pushed (8):** bevy-glsl-to-spirv 0.2.1, scoped-env 2.1.0 (repo still
  says 2.0.0), bitvec 1.1.1 (repo says 1.1.0), secp256k1 0.29.100, hex_lit 0.1.1 (repo says
  0.1.0), strip-ansi-escapes 0.2.1 (repo says 0.2.1-pre), console_error_panic_hook 0.1.7 (repo says
  0.1.6; 0.1.7 only in an unmerged PR), ctor 0.1.26 (repo got a 0.1.26 bump five months later, after
  a syn 2 upgrade). Repo link is right, but the released source cannot be matched to any commit in
  it, so the repo's Scorecard is about code next to, not exactly, what was published. Dropping these 21 plus 4 other doubtful links moves the Cargo median 53% -> 52%
(9 of 44 roots move).

**Bundled npm dependencies always get 0 OSV advisories** (bundled118.py,
pilot118_check/bundled_report.txt). deps.dev names bundled deps by path (`npm>12.2.3>tar`); #118
sends that name to OSV unchanged and OSV returns `{}`.
- `2026-12-17-npm-pypi-top5000/nodes.csv`: 966 such rows in 11 roots, all recorded as 0; 113 also
  have no repo link.
- Re-queried with the real name (after the last `>`): 31 of 691 distinct packages have advisories,
  e.g. `tar@7.5.22` (23) and `glob@13.0.6` (3).
- Roots affected: github-release-notes (18 packages, 59 advisories), grunt-contrib-nodeunit (11, 25),
  npm (3, 28), semantic-release (3, 28), zuul (2, 3).
- Effect on #118's advisory section: semantic-release (score 7.2) becomes a root with an advisory,
  npm score >= 7 goes from 9 of 53 to 10 of 53; npm/cli (6.9) moves in the below-7 group.
- Fix: strip up to the last `>` before the OSV query and the repo lookup.

Posted on wg-bear#118: https://github.com/ossf/wg-bear/issues/118#issuecomment-7846337607

## wg-bear#114 pilot, Maven rows (maven114.py, recompute114.py, 2026-12-20)
SxBxcoder/bear-inherited-risk-pilot at c473213: 9 Maven roots, 83 unique Maven package versions
(roots + deps). For each: repo from the version's own POM `<scm>` (following `<parent>` POMs; Apache
gitbox URLs mapped to their `apache/<name>` GitHub mirror), GitHub's canonical name, Scorecard under
each name, a tag for the version, pre-release flag. Output: pilot114_check/maven.json, report.txt.

Maven has no published commit (no `gitHead` / `.cargo_vcs_info.json`), so a version can only be tied to a
repo through the POM and tags. Every POM-named GitHub repo matched deps.dev where both had one.

What changes the pilot's scores:
- **Casing (6 versions):** deps.dev gives lowercase ids; Scorecard only answers to GitHub's casing.
  `FasterXML/jackson-databind` (7.8, two versions, one is a root), `FasterXML/jackson-module-scala`
  (5.4), `EsotericSoftware/kryo` (4.7), `JetBrains/kotlin` (4.8), `JetBrains/intellij-community` (3.7).
  (`bndtools/bnd` also had no score in the pilot but is lowercase; 4.9 now.)
- **deps.dev has no repo, the POM names one (15 + 5 by hand):** mostly Apache: the POM `<scm>` points
  at gitbox.apache.org, deps.dev records nothing, the GitHub mirror has Scorecard (commons-lang 7.9,
  commons-text 8.4, avro 7.3, httpcomponents 7.4/7.6, spark 5.6, ...). By hand (no `<scm>`, svn or an
  inherited `${...}` URL): kafka-clients -> apache/kafka 6.0, hadoop-client-* -> apache/hadoop 7.8,
  commons-io 7.8, commons-math3 8.7. Two of these are roots (kafka-clients, spark-core) and one more
  (httpclient5) is a root, so 3 of 9 roots had no score only because the repo link was missing.
  Left with no repo: 3 osgi.org artifacts, jsr305 (code.google.com / svn).
- **Moved repo (3):** square/okhttp and square/okio moved to lysine-dev. deps.dev and the POM name
  lysine-dev; Scorecard only has the old names (square/okhttp 7.0, square/okio 6.8).
- **Stale result:** log4j2's Scorecard is from 2024-04-22. The pilot has no age rule, so log4j-core
  (root) gets 8.3 from a result 2.5 years old.

What the roots measure:
- **Pre-release roots:** the pilot takes deps.dev's default version, which for Maven is the highest
  version including pre-releases. netty-handler -> 5.0.0.Alpha2 (2015, the abandoned Netty 5 line; spark
  in the same sample uses netty 4.2.13), log4j-core -> 3.0.0-beta3, httpclient5 -> 5.7-beta1 (5.7 final
  was published 2026-12-13; deps.dev's default is 5.7 now).
- jackson-databind 2.23.1 (published 2026-12-13) has 0 dependencies in the pilot; its POM lists 14
  (with test scope). Same deps.dev cutoff SxBxcoder reported on #44.

Recomputed with the pilot's own rules (good root >= 6, weak dep < 6, no score is not weak):

| scenario | good roots | good roots with a weak dep | deps scored | weak deps |
|---|---|---|---|---|
| pilot as published | 4/9 | 3 | 46/76 | 19 |
| A: casing + POM repo | 7/9 | 5 | 68/76 | 29 |
| B: A + old name for moved repos | 8/9 | 6 | 70/76 | 29 |
| C: B + results older than 90 days as no data | 7/9 | 5 | 67/76 | 29 |

The share of good roots with a weak dep stays about the same (3/4 -> 5/7 or 6/8), but which roots
count changes (kafka-clients, httpclient5, okhttp join; log4j-core leaves under C), Scorecard coverage
of deps goes from 61% to 88-92%, and weak deps go from 19 to 29. Not recomputed: netty-handler with a
stable 4.x version.
