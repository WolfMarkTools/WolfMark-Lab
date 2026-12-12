---
name: repro-proof
description: Use when a local or CI failure needs a durable failing reproduction before any fix, when deciding whether a failure is flaky, pre-existing, infrastructure, or a real code defect.
---

# ReproProof

A failure report/log exists and the next step must be proof it reproduces — not a speculative fix or a blind retry.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/repro-proof:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from reproproof import build_report, verify_repair
r = build_report('FAILED test_x - AssertionError', ['python3', '-m', 'pytest', '-q'])
print(r['classification'], r['reproduction_proven'])
```

## Worked example

```python
import sys, tempfile, pathlib
# Flaky is only labelled after isolated reruns with mixed results.
d = pathlib.Path(tempfile.mkdtemp())
(d/'counter.py').write_text("from pathlib import Path\np=Path('count.txt')\nn=int(p.read_text()) if p.exists() else 0\np.write_text(str(n+1))\nraise SystemExit(0 if n%2 else 1)\n")
from reproproof import build_report
r = build_report('FAILED something', [sys.executable, 'counter.py'], cwd=d, runs=4)
print(r['flaky_labelled'], r['reproduction_proven'])
```

Expected: `flaky` is only concluded after isolated reruns with mixed results; infrastructure/cancelled output is never treated as a code defect; the same command is re-run after repair.

## Limits

- Core is local-first; CI-platform log ingestion follows the same report shape (adapter work).
- Secrets in failure text are redacted in stored reports.
- Change-related vs pre-existing attribution needs a clean-baseline run (the harness supports it).

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/repro-proof -v
```
