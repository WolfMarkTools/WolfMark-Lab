# EnvVault

Secret-blind environment access for coding agents. EnvVault splits a project's `.env` into an agent-safe structure view (key names, value kinds, redacted examples) and a sealed values store. Agent commands run through a wrapper that injects real values into the child process, redacts secret-shaped output before the agent sees it, and writes a local access log naming keys (never values) per command. Local-first: no account, no hosted service, no values file the agent can read.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout. Add this directory (and `tools/shared`) to `PYTHONPATH`, or run the module from the repo root:

```bash
python3 tools/envvault/envvault.py --help
```

## Usage

```bash
# Human side, once: generate a keyfile and seal the values.
python3 tools/envvault/envvault.py init --env .env --out .env.vault --key .envvault.key

# Agent side: read only the structure (names, kinds, redacted examples).
python3 tools/envvault/envvault.py structure

# Run a command with values injected; output is redacted, access is logged.
python3 tools/envvault/envvault.py run -- python3 -m pytest -q

# Human side: change a value without editing the sealed file by hand.
python3 tools/envvault/envvault.py set API_SECRET_KEY new-value
```

As a library:

```python
from envvault import Vault
v = Vault.load(".env.vault", ".envvault.key")
print(v.structure())  # safe to show an agent
r = v.run_command(["python3", "-m", "pytest", "-q"], log_path=".envvault.log")
print(r["exit_code"])
```

## Tests

```bash
python3 -m unittest discover -s tools/envvault -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

- Sealing is stdlib cryptography (PBKDF2 + HMAC stream + integrity tag), not a managed KMS or OS keychain integration. Anyone holding both the keyfile and the sealed file can recover values; protect the keyfile like the `.env`.
- Redaction covers known injected values and common secret-shaped assignments; a program that transforms a value (base64, hex, hashing) can still leak derived forms. This keeps casual transcript leakage down; it is not a DLP system.
- Child processes inherit the injected environment, so code the agent writes can still print values itself — output redaction catches the common shapes, by design.
- Team sharing, cloud sync, and provider importers are out of scope for v0.1.
