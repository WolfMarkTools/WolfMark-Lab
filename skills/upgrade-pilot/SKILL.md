---
name: upgrade-pilot
description: Use when reviewing a dependency bump (especially a major version) and you need the breaking changes, migration steps and affected call sites identified before editing code.
---

# Upgrade Pilot

An incumbent bump PR (Dependabot/Renovate-style) tells you versions changed; this packet tells you what will break and where.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/upgrade-pilot:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from upgrade_pilot import build_packet, render_markdown
p = build_packet('old-lib-dir', 'new-lib-dir', 'src', old_version='1.0.0', new_version='2.0.0')
print(p['breaking_identified'], p['migration_steps'])
```

## Worked example

```python
import tempfile, pathlib, json
d = pathlib.Path(tempfile.mkdtemp())
(d/'old').mkdir(); (d/'new').mkdir()
(d/'old/index.js').write_text('function render(h){return h}\nmodule.exports={render};\n')
(d/'new/index.js').write_text('function renderHtml(h){return h}\nmodule.exports={renderHtml};\n')
(d/'new/CHANGELOG.md').write_text('# changelog\n## 2.0.0\n### BREAKING\n- rename render to renderHtml\n')
(d/'src').mkdir(); (d/'src/app.js').write_text("lib.render('x');\n")
from upgrade_pilot import build_packet
p = build_packet(d/'old', d/'new', d/'src', old_version='1.0.0', new_version='2.0.0')
print(p['breaking_identified'], p['migration_steps'], p['affected_call_sites'])
```

Expected: on the repo fixture (rename + removal + default flip) all three breakages are identified pre-edit with call sites, and a patch bump correctly identifies none.

## Limits

- Layered over incumbent bump PRs: it never opens bump PRs and never edits manifests/lockfiles.
- Changelog parsing covers common idioms (rename X to Y / X removed / defaults to); unparsed prose is not invented into steps.
- Export diffing currently covers JavaScript modules; validation evidence is supplied by the caller (Semantic Verify) or reported unproven.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/upgrade-pilot -v
```
