# Mainstay

The 1,200 most-downloaded Python packages, read from PyPI's own 30-day download counts and each package's registry page. Two questions: how concentrated the ecosystem is, and how much of its weight sits in packages that have not shipped in years. Live at **https://sandeep-136.github.io/mainstay/**

## What it shows

- **Concentration**: the top 10 packages take 11.6% of these downloads, the top 100 take 53.3% and the top 500 take 88.9%, with a Gini of 0.686 and an HHI of 0.00406. A Lorenz curve on the page draws the same fact.
- **Recency**: 7.2% of the downloads measured sit in packages that have not shipped a release in over two years. The page buckets every package by days since its last release and names the biggest of the dormant ones.
- **Dependencies**: the median package declares 3 dependencies, a quarter declare none, and the largest declares 928.
- A filterable table of the top 40 and a page per package with its rank, share, release history and what the number does not say.

## How it is built

- `fetch.py` reads the public top-pypi-packages dataset (30-day counts built from PyPI's download logs), takes the top 1,200, and enriches each one from `pypi.org/pypi/<package>/json`: last release, release count, declared dependencies, summary.
- `analyse.py` computes the concentration measures, the recency buckets, the dormant share, the dependency stats and the Lorenz points, and writes `api/v1/summary.json` and `api/v1/packages.json`.
- The page is static and reads those two files. A GitHub Action rebuilds the snapshot weekly.

## What it does not say

- A download is a download. CI, mirrors, containers and automated installs all count, so this is not a count of people or projects.
- Dormant is not abandoned: a small, finished package can be correct for years. This measures shipping, not maintenance effort, security or quality.
- Declared dependencies are metadata, not what actually installs: extras, conditional requirements and transitive trees are not counted.
- The list is bounded at 1,200 packages chosen by download count, so the long tail is invisible by construction.

## Tests

```
python3 -m unittest -q test_analysis.py
```

16 tests, no network: the top-N share, the Gini against known values (equal values give 0, one holder in four gives 0.75), the HHI, every recency bucket boundary, the Lorenz curve's endpoints and monotonicity, and a full build on a small synthetic payload checking that the buckets account for every download and that a dormant package is counted and named.

## Run it

```
python3 fetch.py            # enrich the top 1,200 (about four minutes, one request each)
python3 analyse.py          # writes api/v1/
python3 -m http.server 8000 # then open http://localhost:8000/
```

Standard library only, no dependencies.

A project by Sandeep Sagar
