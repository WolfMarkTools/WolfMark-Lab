---
name: cold-case
description: Use before re-proposing an approach that may already have been tried, reverted, or rejected in review, to retrieve the original objection verbatim and check whether it still binds today.
---

# Cold Case

A fresh agent session is about to redo settled work; institutional 'we tried that' lives in revert commits and closed PRs, not in current code.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/cold-case:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from cold_case import check_proposal, validate_waiver
precedents = [{'id': 'P1', 'kind': 'revert', 'artifact': 'commit abc123', 'quote': 'OOMed prod; do not reintroduce', 'paths': ['src/cache.py'], 'symbols': ['RedisCache'], 'blocker_check': 'path_absent:src/disk_cache.py'}]
r = check_proposal({'paths': ['src/cache.py'], 'symbols': ['RedisCache']}, precedents, '.')
print([(x['precedent'], x['classification']) for x in r['results']])
```

## Worked example

```python
import tempfile, pathlib
# Expired precedent: the blocking condition has since been resolved in-tree.
d = pathlib.Path(tempfile.mkdtemp()); (d/'src').mkdir()
(d/'src/safe.py').write_text('def safe_xml_parser(): pass\n')
prec = [{'id':'P2','kind':'closed-pr','artifact':'PR #77','quote':'blocked: parser vulnerable to XXE','paths':['src/parse.py'],'symbols':['XmlParser'],'blocker_check':'symbol_absent:safe_xml_parser'}]
from cold_case import check_proposal
r = check_proposal({'paths':['src/parse.py'],'symbols':['XmlParser']}, prec, d)
print([(x['precedent'], x['classification']) for x in r['results']])
```

Expected: a precedent whose blocker still holds is `still-binding` with the verbatim objection quoted; if the blocking condition has since been resolved in-tree it is `expired` (reopened), never silently dropped; keyword-only matches are not flagged.

## Limits

- Precedent records are supplied data (exported from git/PR history); ingestion adapters are follow-up work — nothing is scraped.
- Waivers need a distinction cited to an existing repository fact; stylistic rewording is rejected.
- Unknown blocker conditions classify `inconclusive`, never `expired`.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/cold-case -v
```
