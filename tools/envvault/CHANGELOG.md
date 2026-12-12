# Changelog — EnvVault

## 0.1.1 — 2026-12-12

- Redact every nonempty vault secret literally, regardless of length (shared redaction skips values under six characters, so short secrets printed bare leaked).
- Redact full stderr before truncating to 2,000 characters (truncating first leaked a secret suffix straddling the cut).
- Fix the `set` command: the positional key argument and optional `--key` flag shared one argparse destination; `--key` now uses its own destination.
- Regression tests for all three: short-secret bare print, secret straddling the stderr cut, and the documented `set` invocation.

## 0.1.0 — 2026-12-12

- Initial release in WolfMark-Lab `tools/`: .env parsing with value-kind classification, agent-safe structure view, sealed values store (PBKDF2 + HMAC stream, integrity-checked), inject-without-printing command runner with output redaction and a key-names-only access log, CLI (`init`/`structure`/`set`/`run`), and Agent Skill wrapper under `skills/envvault/`.
