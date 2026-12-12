# BugBundle

Turns a human bug report into a local, agent-ready bundle. A small dependency-free browser snippet collects the page URL, viewport, console errors, failed requests, the clicked element, and the reporter's own words; BugBundle sanitizes secrets out of URLs and console text, then writes a folder containing `bundle.md` (written for a coding agent: summary, environment, steps, errors, first action), `bundle.json` (sanitized capture), and a copied screenshot when one is supplied. No account, no hosted board, no per-seat rent.

## Install

No install step for the builder: Python 3.10+ standard library only, from a WolfMark-Lab checkout. The capture side is a single JS file (`capture.js`) pasted into a page console or injected by your own tooling.

## Usage

1. On the page where the bug is visible, paste `capture.js` into the devtools console, click the broken thing, then run:

   ```js
   window.__bugbundle.copy("Checkout button does nothing on mobile");
   ```

   That puts the capture JSON on the clipboard. Save it as `capture.json`.
2. Build the bundle (attach a screenshot if you took one):

```bash
python3 tools/bugbundle/bugbundle.py build capture.json --out bug-bundle --screenshot screenshot.png
```

3. Hand the folder to your agent:

```bash
cat bug-bundle/bundle.md
```

As a library:

```python
from bugbundle import build_bundle
summary = build_bundle(capture_dict, "bug-bundle", screenshot="screenshot.png")
print(summary)  # {'out_dir': ..., 'console_errors': 2, 'failed_requests': 1, ...}
```

## Tests

```bash
python3 -m unittest discover -s tools/bugbundle -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

- The snippet only sees console entries logged after it runs (it does capture uncaught errors and unhandled rejections). Zero-size resource timings are reported as status `unknown` — they also occur for successful cross-origin loads under Timing-Allow-Origin masking — so a full network capture still needs an extension or devtools export, which you can pass in as the `network` field of the capture JSON.
- Sanitization redacts secret-shaped assignments and credential query parameters (`token`, `session`, `secret`, `api_key`, `access_token`, `auth`, `password`). It is a practical scrub, not a guarantee: review `bundle.json` before sharing outside the team.
- Screenshot capture is deliberately out of the snippet (no bundled page-rendering library); attach one with `--screenshot`.
