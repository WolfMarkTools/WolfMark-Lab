# UI Proof

Browser-journey evidence rules for agent UI work: visible criteria need DOM + screenshot evidence, interaction criteria can never pass from a screenshot alone (postcondition must be observed), console errors and failed required network requests fail the proof, viewports and masked regions recorded. Core is dependency-free Python; an optional Playwright adapter (`adapters/`, requires `playwright-core` + a Chromium) runs real journeys. Smoke checks are not accessibility-compliance claims.

## Install

No install step: Python 3.10+ standard library only, run from a WolfMark-Lab checkout (no `pip install` needed). Add this directory to `PYTHONPATH` or run from the repo root with the test command below.

## Usage

```python
from ui_proof import evaluate
print(evaluate({'name':'j','criteria':[{'kind':'interaction'}]}, {'screenshot_taken': True, 'interacted': False})['pass'])  # False: screenshot alone proves nothing
```

## Tests

```bash
python3 -m unittest discover -s tools/ui-proof -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

See the module docstring for scope and honest limits; unavailable environments are reported as unproven rather than passed.
