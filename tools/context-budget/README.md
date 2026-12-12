# Context Budget

Advisory analyser for tool/MCP context cost: inventories configured tools with estimated token footprint, recommends the smallest relevant subset per task within a budget (irrelevant tools itemised), and enforces bounded retries with diagnosis history. Advisory only — never mutates host configuration. Token estimates are a labelled heuristic, and a token saving is never reported as a quality win without success data.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from context_budget import recommend
print(recommend('create github issue', [{'name':'github','tools':[{'name':'create_issue','description':'Open a GitHub issue'}]}], 10000)['selected'])
```

## Tests

```bash
python3 -m unittest discover -s tools/context-budget -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
