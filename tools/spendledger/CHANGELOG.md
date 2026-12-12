# Changelog — SpendLedger

## 0.1.1 — 2026-12-12

- Parse Codex `token_count` rollout events (`payload.info.last_token_usage`) when a file has no `token_usage_record` entries; mixed files still count records only, so nothing double-counts.
- Evaluate monthly budgets against the current calendar month instead of the rolling report window.
- Expand `~` in log directory paths in `collect()` and CLI existence checks.
- Reject nonpositive budgets when saving; positive spend against a zero limit (hand-edited file) now reports over instead of silently ok.
- Regression tests for all four fixes.

## 0.1.0 — 2026-12-12

- Initial release in WolfMark-Lab `tools/`: Claude Code + Codex local log parsers, per-project/day/model token aggregation, estimated costs from an editable price table (unknown models counted separately), per-project monthly budgets with warn/over evaluation, CLI (`report`/`budget`/`alerts`), tests, and Agent Skill wrapper under `skills/spendledger/`.
