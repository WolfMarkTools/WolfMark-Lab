# Release Captain

Evidence-backed release/preflight packet: git cleanliness, version↔changelog alignment, package contents (`npm pack --dry-run` where available) scanned for secret-like files, licence presence, and supplied build/test evidence (or `unproven`). Always stops before tag/publish — publishing stays a separate explicit approval.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from release_captain import build_packet
p = build_packet('.'); print(p['readiness'], p['stops_before_publish'])
```

## Tests

```bash
python3 -m unittest discover -s tools/release-captain -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
