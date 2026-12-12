# ReviewTrace

Evidence-grounded, low-noise review filter over tool-backed findings (e.g. Semantic Verify diagnostics mapped to a diff): style/nit findings and evidence-free speculation dropped by default, near-duplicate suppression, severity/confidence ordering, hard finding cap. Never auto-approves. A labelled benchmark script is in `benchmarks/`; no comparative precision claims are made without a labelled field set.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from reviewtrace import review
print(review([{'path':'a.py','line':1,'kind':'test-failure','evidence':'pytest FAILED','confidence':0.9,'severity':'high'}])['counts'])
```

## Tests

```bash
python3 -m unittest discover -s tools/reviewtrace -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
