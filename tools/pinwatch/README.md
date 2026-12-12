# PinWatch

Pins installed agent skills and MCP server configurations into a local lockfile, then later reports silent drift in plain language. A pin records file hashes plus a capability manifest: scripts present, network hosts referenced, environment variables requested, shell-execution patterns, and (for MCP servers) command, args, endpoint host, and env keys. `check` re-scans and diffs; nothing is re-approved silently — a human reads the changes and runs `accept` to re-pin. Local files only: no marketplace, no ratings, no cloud monitoring.

## Install

No install step: Python 3.10+ standard library only, from a WolfMark-Lab checkout.

## Usage

Pin an installed skill directory and an MCP config file:

```bash
python3 tools/pinwatch/pinwatch.py pin ~/.agents/skills/my-skill ~/.config/myapp/mcp.json --lock pinwatch.lock.json
```

Later (for example at agent start, or in a shell profile), check for drift. Exit code 1 means drift was found:

```bash
python3 tools/pinwatch/pinwatch.py check ~/.agents/skills/my-skill ~/.config/myapp/mcp.json --lock pinwatch.lock.json
```

After reading the reported changes and deciding they are intended, re-pin one item (use the full item ID printed by `pin`/`check`, which is namespaced by source path, e.g. `skill:my-skill@1a2b3c4d`). `accept` updates only that item — other pins in the same file stay untouched:

```bash
python3 tools/pinwatch/pinwatch.py accept skill:my-skill@1a2b3c4d ~/.agents/skills/my-skill --note "reviewed 2026-12-12"
```

If a pinned server was intentionally removed, acknowledge the removal itself (deletes only that stale pin):

```bash
python3 tools/pinwatch/pinwatch.py accept-removal mcp:old-server@1a2b3c4d
```

As a library:

```python
from pinwatch import pin, check
pin(["~/.agents/skills/my-skill"], "pinwatch.lock.json")
print(check(["~/.agents/skills/my-skill"], "pinwatch.lock.json"))  # {}-valued = no drift
```

## Tests

```bash
python3 -m unittest discover -s tools/pinwatch -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

- Capability extraction is lexical (regexes over text). Obfuscated or dynamically constructed behaviour (string concatenation, `eval`, encoded payloads) can evade it; treat a clean check as "nothing obvious changed", not a safety proof.
- MCP capability is the static config (command/args/env/endpoint host). Remote servers that change their tool list server-side are only caught if you re-pin through a local inspect step — out of scope for v0.1.
- File scanning caps at 500 files and 1 MB per file for capability extraction (hashes always cover full content); oversized trees are truncated, and the manifest's `file_count` shows the scanned count.
- `accept` trusts the operator. PinWatch surfaces change; the judgement stays human.
