---
name: release-captain
description: Use when preparing a release and you need a preflight evidence packet — git cleanliness, version/changelog alignment, exact package contents, secret-like file scan — before approving a publish.
---

# Release Captain

You are about to tag/publish and want one packet showing readiness, proposed version, contents, and proof status.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/release-captain:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from release_captain import build_packet, packet_markdown
p = build_packet('.', evidence={'status': 'pass'})
print(p['readiness'], p['stops_before_publish'])
print(packet_markdown(p))
```

## Worked example

```python
import json, subprocess, tempfile, pathlib
# Fixture: version/changelog mismatch must block readiness.
d = pathlib.Path(tempfile.mkdtemp())
subprocess.run(['git','init','-q'],cwd=d); subprocess.run(['git','config','user.email','t@t.t'],cwd=d); subprocess.run(['git','config','user.name','t'],cwd=d)
(d/'package.json').write_text(json.dumps({'name':'x','version':'1.2.3'}))
(d/'CHANGELOG.md').write_text('# Changelog\n\n## [1.2.2]\n- old\n')
(d/'LICENSE').write_text('MIT\n')
subprocess.run(['git','add','-A'],cwd=d); subprocess.run(['git','commit','-qm','base'],cwd=d)
from release_captain import build_packet
p = build_packet(d)
print(p['readiness'], [f['kind'] for f in p['findings']])
```

Expected: on a fixture with a version/changelog mismatch and a secret-like file the packet reports `blocked`; either way `stops_before_publish` is always true — publishing stays a separate explicit approval.

## Limits

- Preflight only: it never tags, publishes, or creates releases.
- Package inspection uses `npm pack --dry-run` when npm is present, else the git file set; NuGet/PyPI adapters are interface points, not implemented.
- Missing build/test evidence is reported `unproven`, never upgraded.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/release-captain -v
```
