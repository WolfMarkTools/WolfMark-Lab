---
name: envvault
description: Use when a project keeps secrets in .env and an agent needs to run or test the app without seeing real secret values; gives the agent a structure-only view and injects values into child processes unseen.
---

# EnvVault

You need the project's environment values to run commands, but you must not read, print, or copy the secret values themselves.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/envvault:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed.

## Usage

First ask a human to run the one-time setup if `.env.vault` does not exist:

```bash
python3 ~/wolfmark-lab/tools/envvault/envvault.py init --env .env
```

Then work only through the structure view and the run wrapper:

```bash
python3 ~/wolfmark-lab/tools/envvault/envvault.py structure
python3 ~/wolfmark-lab/tools/envvault/envvault.py run -- python3 -m pytest -q
```

```python
from envvault import Vault
v = Vault.load(".env.vault", ".envvault.key")
print(v.structure())  # names/kinds/redacted examples only — safe for you
r = v.run_command(["python3", "-m", "pytest", "-q"], log_path=".envvault.log")
print(r["exit_code"])
```

## Worked example

Expected: `structure` shows `API_SECRET_KEY` as kind `secret` with example `<redacted>` and `readable_by_agent: false`; `run` executes the command with real values injected into the child, redacts any secret-shaped output, and appends an access-log line listing key names only.

## Limits

- Never ask the human to paste `.env` contents into chat; request the structure view instead.
- Output redaction catches known values and common secret shapes, not transformed encodings (base64/hex of a value can still slip). Do not print environment variables yourself; run inspections through `envvault run` and let it redact.
- Anyone with both the keyfile and sealed file can recover values — treat `.envvault.key` as secret material.
- Sealing is stdlib local-tool cryptography, not a managed KMS. Team sharing is out of scope.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/envvault -v
```
