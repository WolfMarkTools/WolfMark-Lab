# Shared core primitives

Secret redaction, content fingerprints, and HMAC approval tokens shared by safe-exec, db-safechange and repro-proof. Single implementation — tools import from here instead of copying.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from wolfmark_core import redact, timed_token, verify_timed_token
print(redact('token=abc123'))
```

## Tests

```bash
python3 -m unittest discover -s tools/shared -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
