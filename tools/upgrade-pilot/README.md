# Upgrade Pilot

Evidence packet layered over incumbent dependency-bump PRs (it never opens bump PRs or edits lockfiles): parses breaking-change/migration statements from the new version's changelog, diffs JS exports, scans the app for affected call sites, and records caller-supplied validation evidence (or `unproven`) with rollback instructions.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from upgrade_pilot import parse_changelog
print(parse_changelog('- rename render to renderHtml'))
```

## Tests

```bash
python3 -m unittest discover -s tools/upgrade-pilot -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
