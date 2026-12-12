---
name: ui-proof
description: Use when UI acceptance criteria need browser-backed evidence — visible elements, click/interaction flows, console errors, failed network requests — instead of source inspection or an HTTP 200.
---

# UI Proof

An agent change touches a web UI and 'it loads' is not proof the journey works.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/ui-proof:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from ui_proof import evaluate
j = {'name': 'checkout', 'criteria': [{'kind': 'visible', 'text': 'Pay now'}, {'kind': 'interaction'}]}
print(evaluate(j, {'dom_text': 'Pay now', 'screenshot_taken': True, 'interacted': False})['pass'])  # False: screenshot alone cannot prove interaction
```

## Worked example

```python
from ui_proof import evaluate
j = {'name': 'pay', 'criteria': [{'kind': 'visible', 'text': 'Pay now'}, {'kind': 'console-clean'}]}
good = evaluate(j, {'dom_text': 'Pay now', 'screenshot_taken': True, 'interacted': True, 'console_errors': []})
noisy = evaluate(j, {'dom_text': 'Pay now', 'screenshot_taken': True, 'interacted': True, 'console_errors': ['TypeError']})
print(good['pass'], noisy['pass'])
```

Expected: with the Playwright adapter (`adapters/` in the tool dir) the same rules run against a real Chromium: good journey passes desktop+mobile, a broken page fails despite HTTP 200, and console/network failures fail the proof.

## Limits

- Python core is dependency-free; the browser adapter needs `playwright-core` plus a Chromium (`PLAYWRIGHT_CHROMIUM_PATH` or a Playwright install).
- Interaction criteria should assert the postcondition state change, not merely that a click happened.
- Accessibility output is a smoke signal only — no compliance claim.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/ui-proof -v
```
