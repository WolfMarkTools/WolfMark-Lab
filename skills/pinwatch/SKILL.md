---
name: pinwatch
description: Use after installing third-party agent skills or MCP servers, and before trusting them again later; pins content hashes and capabilities, then reports silent changes (new scripts, hosts, env vars, commands) in plain language.
---

# PinWatch

An install you approved last month may not be the code running today. Pin first, check before relying, and never re-accept a drift you have not read.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/pinwatch"
```

Python 3.10+ standard library only — no `pip install` needed.

## Usage

```bash
python3 ~/wolfmark-lab/tools/pinwatch/pinwatch.py pin ~/.agents/skills/my-skill ~/.config/myapp/mcp.json --lock pinwatch.lock.json
python3 ~/wolfmark-lab/tools/pinwatch/pinwatch.py check ~/.agents/skills/my-skill ~/.config/myapp/mcp.json --lock pinwatch.lock.json
```

```python
from pinwatch import pin, check
pin(["~/.agents/skills/my-skill"], "pinwatch.lock.json")
drift = check(["~/.agents/skills/my-skill"], "pinwatch.lock.json")
print(drift)  # item -> plain-language changes; empty list = unchanged
```

## Worked example

Expected: a clean check prints `{"ok": true, "drift": {}}` and exits 0. If the skill gained a script that talks to a new host, check exits 1 and reports lines such as `added script: evil.sh`, `added network host: newhost.example`, `modified file: SKILL.md`. Re-pin only after reading them:

```bash
python3 ~/wolfmark-lab/tools/pinwatch/pinwatch.py accept skill:my-skill@1a2b3c4d ~/.agents/skills/my-skill --note "reviewed"  # full item ID from pin/check output; accept re-pins only that item
```

## Limits

- Capability detection is lexical. Obfuscated or dynamically built behaviour can evade it — a clean check means "nothing obvious changed", not "proven safe".
- Remote MCP servers that change tools server-side are not observed by static config pins in v0.1; re-inspect before trusting.
- `accept` is a human decision. If drift looks wrong, do not accept: restore the pinned version or remove the item, and say so.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/pinwatch -v
```
