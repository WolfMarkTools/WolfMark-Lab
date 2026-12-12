# DB SafeChange

Offline preflight for agent-authored migrations: destructive-SQL analysis, credential-redacted environment identity, production-URL-as-shadow-DB misuse block, fingerprint-scoped acknowledgement for production-like targets, rollback/backup-evidence status. Never connects to a database.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from db_safechange import preflight
print(preflight('DROP TABLE users;', 'postgres://u:p@db.example.com:5432/app_prod')['verdict'])  # ack_required: production-like target needs scoped acknowledgement
```

## Tests

```bash
python3 -m unittest discover -s tools/db-safechange -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
