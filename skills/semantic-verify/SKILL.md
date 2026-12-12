---
name: semantic-verify
description: Use when checking a code change with the repository's own build, lint, type and test commands, when you need structured verification evidence instead of claiming tests pass, or when recording TDD red-before-green proof.
---

# Semantic Verify

You need evidence a change actually passes the repo's real checks, in a cheap-to-expensive order, with failures returned as structured diagnostics you can act on.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/semantic-verify:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from semantic_verify import plan, verify
print([c['tool'] for c in plan('.')['checks']])
result = verify('.')
print(result['overall'])
```

## Worked example

```python
import tempfile, pathlib
# A wrong import is caught by the repository's own tooling, before broader tests.
d = pathlib.Path(tempfile.mkdtemp())
(d/'pyproject.toml').write_text('[project]\nname="x"\n')
(d/'app.py').write_text('import does_not_exist_xyz\n')
(d/'test_app.py').write_text('from app import value\ndef test_v():\n    assert value()==42\n')
from semantic_verify import verify
r = verify(d)
print(r['overall'], [x['tool'] for x in r['results']])
```

Expected: prints `fail` with the failing step named; a passing run is never promoted beyond what was actually run.

## Limits

- Detects Python, TypeScript/JavaScript and .NET markers; .NET checks are detected but need the dotnet toolchain installed to be proven.
- The pytest step needs pytest available; missing toolchains report `unproven`, never pass.
- No LSP integration in this version; targeted runs are not full-task proof.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/semantic-verify -v
```
