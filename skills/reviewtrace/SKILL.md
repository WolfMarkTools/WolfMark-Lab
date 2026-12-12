---
name: reviewtrace
description: Use when turning lint/test/typecheck findings on a diff into a short, evidence-backed review list without comment spam, or when triaging bot review comments down to reproducible defects.
---

# ReviewTrace

You have tool diagnostics for a change and need the few high-confidence, evidence-carrying findings, capped and deduped.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/reviewtrace:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from reviewtrace import review, finding_from_tool
findings = [finding_from_tool('src/pay.py', 42, 'pytest', 'charge before validation', 'test_pay.py FAILED', 'critical', 0.95, 'test-failure')]
print(review(findings, changed_files={'src/pay.py'})['counts'])
```

## Worked example

```python
from reviewtrace import review, finding_from_tool
real = finding_from_tool('src/pay.py', 42, 'pytest', 'charge runs before validation', 'test_pay.py FAILED', 'critical', 0.95, 'test-failure')
style = finding_from_tool('src/pay.py', 3, 'ruff', 'line too long', 'ruff E501', 'low', 0.99, 'style')
r = review([real, style], changed_files={'src/pay.py'})
print(r['counts'], [f['kind'] for f in r['findings']])
```

Expected: style/nit findings, evidence-free speculation, low-confidence and off-diff items are dropped with reasons; near-duplicate findings (same tool/path/kind within 2 lines) collapse to one.

## Limits

- Consumes tool-backed findings; raw LLM bot comments need evidence conversion first (prose-only comments are dropped by the evidence rule).
- No comparative precision claims are made: a labelled benchmark ships in the repo (`benchmarks/`) and a field-labelled study is still owed.
- Never auto-approves or merges.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/reviewtrace -v
```
