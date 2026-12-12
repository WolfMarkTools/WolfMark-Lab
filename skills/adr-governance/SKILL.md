---
name: adr-governance
description: Use when a planned change may conflict with recorded architecture decisions, when you need only the decision records that apply to the touched paths, or when an intentional architectural change needs a new ADR proposal.
---

# ADR Governance

Architecture decisions live in ADR files; dumping all of them into context wastes budget and misses the binding constraint.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/adr-governance:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from adr_governance import load_adrs, applicable_adrs, conflicts
adrs = load_adrs('.')
sel = applicable_adrs(['src/api/routes.py'], adrs)
print([a['title'] for a in sel['selected']])
print(conflicts({'src/api/routes.py': "x('/v1_endpoint')"}, adrs))
```

## Worked example

```python
import tempfile, pathlib
d = pathlib.Path(tempfile.mkdtemp()); (d/'docs/adr').mkdir(parents=True)
(d/'docs/adr/0001-api.md').write_text('---\ntitle: API versioning\nstatus: accepted\npaths: [src/api/**]\nforbidden: [v1_endpoint]\n---\n# API\n')
from adr_governance import load_adrs, applicable_adrs, conflicts
adrs = load_adrs(d)
print([a['title'] for a in applicable_adrs(['src/api/routes.py'], adrs)['selected']])
print(conflicts({'src/api/routes.py': "app.get('/v1_endpoint/x')"}, adrs))
```

Expected: only accepted, path-matching ADRs are selected (unrelated ADRs are reported as not loaded); forbidden-pattern hits cite the exact ADR.

## Limits

- This is a Rules Forge extension mode: ADR authoring tools/templates, storage-format choices, and rule resolution stay outside it.
- Frontmatter dialect support is the simple documented form; variants need adapters.
- Existing ADRs are never rewritten — proposals are new files only.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/adr-governance -v
```
