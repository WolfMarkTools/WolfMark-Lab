# ReproProof

Failure-to-fixture triage: classifies failure output (infrastructure/cancelled vs code failure, first causal failure), runs isolated reruns before anything may be labelled flaky, proves a reproduction fails at baseline, re-runs the exact reproduction after repair, redacts secrets.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from reproproof import classify_text
print(classify_text('FAILED test_x - AssertionError')['classification'])
```

## Tests

```bash
python3 -m unittest discover -s tools/repro-proof -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
