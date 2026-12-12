# Changelog — SafeSample

## 0.1.1 — 2026-12-12

- Snapshot via SQLite backup API instead of copying the main file, so committed WAL contents are included consistently.
- Enable `secure_delete` and VACUUM the output so original values do not survive in freed pages of the shared snapshot file.
- Align masking kinds across declared foreign-key relationships (child column adopts the referenced column's kind) so joins survive mismatched classifications.
- Apply collision handling to address masking instead of exempting it, so UNIQUE address columns neither fail nor silently collapse.
- Regression tests for all four fixes.

## 0.1.0 — 2026-12-12

- Initial release in WolfMark-Lab `tools/`: SQLite profiling (name hints + value-shape sampling), deterministic FK-consistent masking (email/phone/card/IBAN/name/address/id/secret kinds), residual verification with an honest unverified-columns list, JSON manifest + Markdown proof note, CLI (`scrub` via positional source + `--out`), tests, and Agent Skill wrapper under `skills/safesample/`.
