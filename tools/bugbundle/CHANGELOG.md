# Changelog — BugBundle

## 0.1.1 — 2026-12-12

- Redact the full Authorization value including the credential after the Bearer/Basic scheme (previously only the first word was consumed, leaving the credential in both artifacts).
- Capture uncaught exceptions and unhandled promise rejections in the browser snippet.
- Report zero-size resource timings as status `unknown` instead of failures (Timing-Allow-Origin masking makes successful cross-origin loads look zero-size); the builder no longer counts status 0 as failed.
- Regression tests for all three fixes.

## 0.1.0 — 2026-12-12

- Initial release in WolfMark-Lab `tools/`: capture-to-bundle builder (sanitized `bundle.md` + `bundle.json`, optional screenshot copy), CLI (`build`), dependency-free browser capture snippet (`capture.js`), tests, and Agent Skill wrapper under `skills/bugbundle/`.
