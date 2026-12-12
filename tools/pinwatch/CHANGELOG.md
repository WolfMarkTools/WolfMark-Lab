# Changelog — PinWatch

## 0.1.1 — 2026-12-12

- `accept` re-pins only the explicitly accepted item instead of every item in the same MCP configuration file.
- Item identities are namespaced by source target (`kind:name@digest`), so same-basename skills and same-name MCP servers in different files no longer collide and overwrite each other. Lockfiles written before this change use the old IDs and need a re-pin.
- `check` reports pinned servers removed from a checked configuration ("removed since pin"); pins from unchecked sources are not flagged.
- Manifests persist canonical resolved source paths, so removal detection works across relative/absolute spellings and working directories.
- New `accept-removal` command clears intentional-removal drift by deleting only the stale pin.
- Regression tests for all fixes.

## 0.1.0 — 2026-12-12

- Initial release in WolfMark-Lab `tools/`: skill-directory and MCP-config scanning with capability manifests (hashes, scripts, network hosts, env refs, execution patterns, MCP command/args/endpoint), lockfile pin/check/accept CLI with plain-language drift reports, tests, and Agent Skill wrapper under `skills/pinwatch/`.
