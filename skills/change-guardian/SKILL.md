---
name: change-guardian
description: Use before and after an agent edits a shared or dirty working tree, when you need to separate the agent's changes from pre-existing user work, enforce a declared file scope, or roll back agent changes without destroying unrelated edits.
---

# Change Guardian

You are about to let an agent work in a tree that already has uncommitted user changes, or you must undo agent work safely afterwards.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/change-guardian:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from change_guardian import ChangeGuardian
g = ChangeGuardian('.', '/tmp/change-guardian-state')
g.baseline_capture()          # before agent work
after = g.changes_since_baseline()
print(after['agent_attributed'], after['preexisting_unchanged'])
g.rollback()                   # only agent-attributed changes; fails closed on overlap
```

## Worked example

```python
import tempfile, pathlib, subprocess
# Dirty-tree fixture: user work exists before the agent starts.
d = pathlib.Path(tempfile.mkdtemp())
subprocess.run(['git','init','-q'],cwd=d); subprocess.run(['git','config','user.email','t@t.t'],cwd=d); subprocess.run(['git','config','user.name','t'],cwd=d)
(d/'a.py').write_text('A=1\n'); (d/'b.py').write_text('B=1\n')
subprocess.run(['git','add','-A'],cwd=d); subprocess.run(['git','commit','-qm','base'],cwd=d)
(d/'b.py').write_text('B=2-user\n')  # pre-existing user edit
from change_guardian import ChangeGuardian
g = ChangeGuardian(d, pathlib.Path(tempfile.mkdtemp())); g.baseline_capture()
(d/'a.py').write_text('A=2-agent\n')  # agent work
ch = g.changes_since_baseline()
print(ch['agent_attributed'], ch['preexisting_unchanged'])
g.rollback()
print('a.py restored:', (d/'a.py').read_text().strip(), '| user edit kept:', (d/'b.py').read_text().strip())
```

Expected: on a dirty fixture tree the manifest separates agent changes from pre-existing staged/unstaged/untracked work, and rollback preserves the user's files byte-for-byte.

## Limits

- Renames are reported as create+delete (no rename detection in this version).
- Baseline snapshots copy file contents, so very large trees cost disk/time.
- Rollback refuses (fails closed) when a later edit overlaps an agent-touched file; resolve manually.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/change-guardian -v
```
