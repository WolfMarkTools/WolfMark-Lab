# Safe Exec

Portable allow/deny/ask policy engine for agent shell commands: risk classification (destructive filesystem/git/database, secret-sensitive, network pipe-to-shell, production-labelled), env/`~` expansion before matching, unresolved expansion requires approval, explicit deny can never be overridden by an approval token, short-lived fingerprint-scoped single-use tokens, redacted audit records. Includes a Git pre-commit hook adapter and a Claude Code PreToolUse adapter (see `adapters/`). This is a policy wrapper, not an OS sandbox.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from safe_exec import DEFAULT_POLICY
print(DEFAULT_POLICY.decide('rm -rf /')['decision'])  # deny
```

## Tests

```bash
python3 -m unittest discover -s tools/safe-exec -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
