# ADR Governance (Rules Forge extension)

Path-scoped architectural-decision selection for Rules Forge: discovers ADR markdown, loads only accepted ADRs matching the changed paths (unrelated ADRs never enter context), surfaces conflicts with ADR provenance, and drafts new proposals without rewriting existing decisions. Boundary: ADR authoring tools/templates and rule resolution stay outside — see README notes in code.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from adr_governance import load_adrs, applicable_adrs
print([a['title'] for a in applicable_adrs(['src/api/x.py'], load_adrs('.'))['selected']])
```

## Tests

```bash
python3 -m unittest discover -s tools/adr-governance -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
