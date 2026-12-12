---
name: repomap
description: Use when onboarding to an unfamiliar repository or planning an agent task, to get a selective map — entry points, build/test commands, likely files, generated areas — within a small context budget instead of a full tree dump.
---

# RepoMap

You need orientation fast and every included item should carry its selection reason.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/repomap:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from repomap import selective_map
m = selective_map('.')
print(m['est_tokens'], 'tokens vs a full listing')
print(m['text'])
```

## Worked example

```python
import repomap, subprocess, sys, json
# CLI form on this repository (run from a WolfMark-Lab checkout):
p = subprocess.run([sys.executable, 'tools/repomap/repomap.py', '.', '--json'], capture_output=True, text=True)
m = json.loads(p.stdout)
print(m['est_tokens'], 'estimated tokens for', m['repo_files'], 'files')
```

Expected: on a 544-file repo the map is ~62 estimated tokens vs ~5,800 for the listing, while still naming entry, tests, scripts and generated areas (validated in the repo benchmark).

## Limits

- Below ~15 files a plain listing is cheaper — the map flags this (small-repo note).
- This is a Rules Forge mode producing task context; instruction/policy resolution stays in Rules Forge.
- Commands in the map are read from manifests at generation time — regenerate after layout changes; stale maps must not be trusted as instructions.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/repomap -v
```
