# Change Guardian

Transactional safety layer for agent work on a shared tree: baseline manifest (hashes + content snapshot + git dirty set), agent-vs-pre-existing attribution, declared-scope checks, and rollback of agent-only changes that fails closed when a later user edit overlaps. Never uses `git reset --hard`. Pin-by-hash/seal also works on any directory (e.g. a skill bundle).

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from change_guardian import ChangeGuardian
g = ChangeGuardian('.', '/tmp/state'); g.baseline_capture(); print(g.changes_since_baseline())
```

## Tests

```bash
python3 -m unittest discover -s tools/change-guardian -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
