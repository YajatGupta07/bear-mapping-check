# bear-mapping-check

Checks the package -> source repository link that inherited-risk studies in
[ossf/wg-bear](https://github.com/ossf/wg-bear) use before joining Scorecard results.
Findings: [FINDINGS.md](FINDINGS.md).

Sample: the npm, PyPI and crates.io rows of
[bhuvan-somisetty/scorecard-thresholds-check@a4d2853](https://github.com/bhuvan-somisetty/scorecard-thresholds-check/tree/a4d2853)
(`data/dependencies.csv`, Apache-2.0), from wg-bear#69.

## Run

Needs Python 3.11+ and an authenticated `gh` CLI.

```bash
mkdir -p upstream69
gh api repos/bhuvan-somisetty/scorecard-thresholds-check/contents/data/dependencies.csv?ref=a4d2853 \
  -H "Accept: application/vnd.github.raw" > upstream69/dependencies.csv
python3 collect.py              # deps.dev, npm/PyPI registry, GitHub, Scorecard API -> cache/
python3 analyze.py > report.txt # casing, renames, forks, deleted repos -> per_package.json
python3 stale.py                # stale Scorecard records from wrong-case lookups
python3 verify.py > verify_report.txt   # does the linked repo contain the package?
python3 -m pytest test_analyze.py
```

Every response is cached under `cache/`, so a second run is offline. The cache is not committed:
the raw registry responses contain maintainers' contact details.

## Files

- `report.txt`, `per_package.json`: mapping checks per package version.
- `verify_report.txt`, `verify_results.json`: repo-contains-package outcome per package version.

Results are a snapshot from 2026-12-12/14; registries and the Scorecard API change over time.

I used Claude (AI) to help write these scripts. I checked the results by hand and can explain them.
