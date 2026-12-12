# SafeSample

Turns a database into an agent-safe sample. SafeSample profiles columns for PII shapes (by column name and by sampled values: emails, phones, card numbers, IBANs, JWT-like tokens, secret-sounding names, person/address fields, id columns), then writes a scrubbed copy in which the same original value always maps to the same masked value — so foreign-key joins and uniqueness survive. It emits a JSON manifest and a Markdown proof note stating exactly what was masked and listing columns that were **not** verified (ordinary-looking text is never certified PII-free). Input databases are never modified, and everything runs locally.

## Install

No install step: Python 3.10+ standard library only (uses the bundled `sqlite3` module), from a WolfMark-Lab checkout.

## Usage

```bash
python3 tools/safesample/safesample.py prod.db --out sample.db
# writes sample.db, sample.db.manifest.json and sample.db.manifest.json.md
```

```bash
cat sample.db.manifest.json.md   # proof note: masked columns + residual risk
sqlite3 sample.db "SELECT COUNT(*) FROM orders o JOIN users u ON u.id = o.user_id;"
```

Keep a column unmasked on purpose (for example a reference column):

```bash
python3 tools/safesample/safesample.py prod.db --out sample.db --keep-column users.notes
```

As a library:

```python
from safesample import scrub, proof_note
manifest = scrub("prod.db", "sample.db", seed="my-project-v1")
print(proof_note(manifest))
```

## Tests

```bash
python3 -m unittest discover -s tools/safesample -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

- v0.1 engine is SQLite. The detector/mapper core is database-agnostic, but Postgres/MySQL adapters are not included yet; do not point it at a server database expecting a dump.
- Masking is built in memory per run, so very large databases need the streaming follow-up rather than v0.1.
- Detection is heuristic (names + sampled shapes). Free-text columns that merely look ordinary are listed as unverified, never certified safe. Review the proof note before handing a snapshot to anyone or any agent.
- Deterministic per seed: anyone with the seed and the mapping logic can recognise equal values across snapshots. Use a fresh seed per customer/tenant snapshot.
