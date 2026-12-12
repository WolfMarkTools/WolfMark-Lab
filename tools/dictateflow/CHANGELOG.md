# Changelog — DictateFlow

## 0.1.1 — 2026-12-12

- Bug template renders every expected and actual statement instead of only the first of each.
- Ticket template keeps dictated steps in Context when expectations are also present (steps previously dropped unless they became the acceptance criteria).
- Engine commands are parsed with `shlex` so quoted binary paths containing spaces work; a missing slash-path binary now raises a clear RuntimeError instead of a raw FileNotFoundError.
- Regression tests for all three fixes.

## 0.1.0 — 2026-12-12

- Initial release in WolfMark-Lab `tools/`: deterministic transcript formatting into bug-report, ticket, and agent-prompt Markdown templates (filler cleanup, sentence classification, spoken step markers), optional local whisper-compatible engine invocation with clear missing-binary errors, CLI (`format`/`transcribe`), tests, and Agent Skill wrapper under `skills/dictateflow/`.
