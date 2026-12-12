# RepoMap (Rules Forge mode)

Selective repository map for onboarding a task: entry points, build/test commands and locations, operational scripts, skills, licence, and generated/do-not-touch areas — each line with its selection reason, within a small token budget instead of a full tree dump. Size gate: below ~15 files a plain listing is cheaper. Produces task context only; rule resolution stays in Rules Forge.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```bash
python3 tools/repomap/repomap.py .
```

## Tests

```bash
python3 -m unittest discover -s tools/repomap -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
