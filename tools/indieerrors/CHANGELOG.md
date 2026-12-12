# Changelog — IndieErrors

## 0.1.1 — 2026-12-12

- Decode `Content-Encoding` (gzip/deflate via stdlib, Brotli via optional `brotli` package) before parsing envelopes, with a decompressed-size limit; compressed SDK submissions no longer fail.
- Handle logentry-only error events in fingerprinting and titles instead of crashing on missing exception/message fields.
- Parse envelope items whose `length` header is omitted (newline-delimited payload) instead of dropping them.
- Scope issue identity to the ingestion project: identical events from different projects no longer merge into one issue. Existing databases keep their old fingerprints for previously ingested empty-project events only; re-ingest to regroup per project.
- Regression tests for all four fixes.

## 0.1.0 — 2026-12-12

- Initial release in WolfMark-Lab `tools/`: Sentry-envelope parser (errors only), fingerprint grouping, local SQLite store with flat retention, HTTP envelope endpoint + CLI (`serve`/`ingest-envelope`/`list`/`packet`), agent-ready Markdown issue packets, tests against a real `sentry-sdk`-generated envelope fixture, and Agent Skill wrapper under `skills/indieerrors/`.
