# Semantic Verify

Repository-aware verification provider: detects a repo's real checks (Python/TypeScript/.NET markers), orders them cheap-first, runs them, and returns structured findings with provenance. Includes bounded repair attempts and TDD red-before-green evidence checks. Unavailable toolchains report `unproven`, never pass.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from semantic_verify import plan, verify
print([c['tool'] for c in plan('.')['checks']])
```

## Tests

```bash
python3 -m unittest discover -s tools/semantic-verify -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
