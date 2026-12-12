---
name: db-safechange
description: Use before running agent-authored SQL or migrations, when you need destructive-change analysis, environment identity checks, and an explicit acknowledgement gate for production-like targets.
---

# DB SafeChange

An agent is about to apply schema/data changes and you must distinguish safe additive migrations from destructive ones before execution.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/db-safechange:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from db_safechange import preflight
print(preflight('CREATE INDEX i ON users(email);', 'postgres://u:p@localhost:5432/app_dev')['verdict'])
print(preflight('DROP TABLE users;', 'postgres://u:p@db.example.com:5432/app_prod')['verdict'])
```

## Worked example

```python
from db_safechange import preflight, Acks
sql = 'ALTER TABLE users ADD COLUMN nickname text;'
url = 'postgres://u:p@db.example.com:5432/app_prod'
print(preflight(sql, url)['verdict'])  # ack_required
tok = Acks().issue(sql, url)
print(preflight(sql, url, ack_token=tok, acks=Acks())['verdict'])  # pass with scoped ack
```

Expected: the additive migration passes; the DROP on a production-like target returns `ack_required` until a scoped acknowledgement is supplied (a general 'continue' is not approval).

## Limits

- Offline SQL-text analysis only — it never connects to a database; live schema tools remain the authority for live introspection.
- Production-likeness is heuristic (host/db naming); unconventional naming can miss — it fails toward ack_required.
- Credentials are redacted from every output; never put real secrets in example URLs.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/db-safechange -v
```
