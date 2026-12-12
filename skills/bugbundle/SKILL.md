---
name: bugbundle
description: Use when a human reports a visual or browser bug vaguely (screenshot plus "this is broken") and you need an agent-ready bundle with steps, console errors, failed requests, viewport, and the clicked element instead of guessing.
---

# BugBundle

A bug was reported by a human with too little detail. Turn it into a bundle an agent can reproduce from, instead of asking the reporter to become a QA engineer.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/bugbundle:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. The browser side is the dependency-free snippet at `tools/bugbundle/capture.js`.

## Usage

On the affected page, paste `capture.js` into the devtools console, click the broken element, then:

```js
window.__bugbundle.copy("Checkout button does nothing on mobile");
```

Save the clipboard JSON as `capture.json`, then build:

```bash
python3 ~/wolfmark-lab/tools/bugbundle/bugbundle.py build capture.json --out bug-bundle --screenshot screenshot.png
```

```python
from bugbundle import build_bundle
print(build_bundle(capture_dict, "bug-bundle", screenshot="screenshot.png"))
```

Then read `bug-bundle/bundle.md` and reproduce from its steps, element path, and first console error before touching code.

## Worked example

Expected: `bundle.md` opens with the reporter's words, lists viewport/URL, numbered steps (or an honest "not provided"), console errors first, failed requests, and a first-action section. Credential query parameters and secret-shaped console assignments are redacted (`token=<redacted>`).

## Limits

- The snippet cannot see console output from before it ran; reload the page with it injected if early errors matter.
- Sanitization is a practical scrub, not a guarantee. Review `bundle.json` before sharing outside the team.
- Screenshots come from the reporter/OS tooling (`--screenshot`); the snippet does not render the page itself.
- If no capture is possible, say exactly which fields are missing instead of inventing steps.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/bugbundle -v
```
