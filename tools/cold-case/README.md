# Cold Case

Precedent checker over repository-history records (reverted commits, closed-unmerged PRs, rejecting comments): ranks by path+symbol overlap (keyword-only matches are dropped), quotes the objection verbatim with its artifact, classifies still-binding/expired/inconclusive from current-tree facts, and requires waivers to cite a repository fact. CI fails only on still-binding precedents without an accepted waiver.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from cold_case import check_proposal
print(check_proposal({'paths':['src/cache.py'],'symbols':['RedisCache']}, [], '.'))
```

## Tests

```bash
python3 -m unittest discover -s tools/cold-case -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
