---
name: safesample
description: Use before giving an agent (or a new hire, or CI) a copy of a real database; produces a scrubbed SQLite sample with deterministic masking that keeps joins working, plus a manifest and proof note of what was masked and what was not verified.
---

# SafeSample

You need realistic data to work against, but the realistic copy contains real people's data. Scrub first; never work from a raw production copy.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/safesample"
```

Python 3.10+ standard library only — no `pip install` needed.

## Usage

```bash
python3 ~/wolfmark-lab/tools/safesample/safesample.py prod.db --out sample.db
cat sample.db.manifest.json.md
```

Work only against `sample.db`. Read the proof note before trusting the snapshot: masked columns are listed with their detector kind, and unverified columns are named as **not certified PII-free**.

```python
from safesample import scrub, proof_note
manifest = scrub("prod.db", "sample.db", seed="my-project-v1")
print(proof_note(manifest))
```

## Worked example

Expected: users' emails become `userNNNNN@example.invalid`, tokens/cards are replaced deterministically, `orders.user_id` still joins to `users.id` (same masking map), and the proof note still lists free-text columns like `notes` as unverified rather than safe.

## Limits

- v0.1 is SQLite only. For server databases, stop and say so rather than improvising with a raw dump.
- Detection is heuristic. Treat the unverified-columns list as your workload: inspect those columns yourself before sharing the snapshot.
- Use a fresh `--seed` per tenant/customer snapshot; deterministic mapping means equal originals are recognisable across snapshots made with the same seed.
- Never scrub in place: the tool refuses when output equals input, and the source is opened read-only.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/safesample -v
```
