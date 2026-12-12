# WolfMark Labs

Small, practical tools for making AI-assisted work more controllable: verified
changes, guarded execution, evidence-backed reviews and releases, and honest
context for coding agents. Most tools are dependency-free Python (or Node)
modules with test suites, and most ship an installable
[skills.sh](https://skills.sh) skill so an agent can use them by name.

> WolfMarkDown has moved to its dedicated repository:
> [WolfMarkTools/WolfMarkDown](https://github.com/WolfMarkTools/WolfMarkDown).

## Install

List every skill available in this repository without installing anything:

```bash
npx skills add WolfMarkTools/WolfMark-Lab -l -y --full-depth
```

Install **all** skills into the current project in one command
(add `-g` instead of running in a project directory to install globally):

```bash
npx skills add WolfMarkTools/WolfMark-Lab --all --full-depth
```

Install a single skill by name (same pattern for every skill listed below):

```bash
npx skills add WolfMarkTools/WolfMark-Lab -s semantic-verify -y --full-depth
```

Skills install into `./.agents/skills/<name>/` in the current project (plus
agent-specific links). Skill text alone is not the tool: each skill explains
how to clone this repository and put the tool on `PYTHONPATH`.

## Tools

- **[Semantic Verify](./tools/semantic-verify/)** — repository-aware build/lint/type/test
  evidence provider with structured diagnostics, bounded repair, and TDD red-before-green checks.
- **[Change Guardian](./tools/change-guardian/)** — baseline manifests, agent-vs-user change
  attribution, declared-scope checks, and fail-closed rollback on shared/dirty trees.
- **[Safe Exec](./tools/safe-exec/)** — portable allow/deny/ask policy for destructive shell
  actions, with scoped approval tokens; ships Git and Claude Code hook adapters.
- **[DB SafeChange](./tools/db-safechange/)** — offline preflight for agent-authored migrations:
  destructive-SQL analysis, redacted environment identity, production acknowledgement gate.
- **[Release Captain](./tools/release-captain/)** — evidence-backed release preflight packet
  (cleanliness, version/changelog, package contents, proof status) that stops before publish.
- **[ReproProof](./tools/repro-proof/)** — failure-to-fixture triage: classifies CI/local
  failures, proves reproductions with isolated reruns, verifies repairs against the same command.
- **[ReviewTrace](./tools/reviewtrace/)** — turns tool findings on a diff into a short,
  evidence-carrying, capped review list; style noise and speculation are dropped with reasons.
- **[Context Budget](./tools/context-budget/)** — advisory inventory of tool/MCP token
  footprint with smallest-relevant-subset recommendations and bounded retries.
- **[UI Proof](./tools/ui-proof/)** — browser-journey evidence rules (visible ≠ interactive,
  console/network failures fail proof) with an optional Playwright adapter.
- **[Contract Proof](./tools/contract-proof/)** — webhook signature fixtures with mandatory
  negative tests (bad signature, tampered raw body, stale replay) and provenance-or-unresolved.
- **[Cold Case](./tools/cold-case/)** — precedent checker over reverted/closed history:
  verbatim objections, still-binding vs expired classification, cited-waiver rule.
- **[RepoMap](./tools/repomap/)** — selective, budget-bounded repository map for onboarding
  (entry points, commands, generated areas), as a Rules Forge mode.
- **[ADR Governance](./tools/adr-governance/)** — path-scoped selection of applicable
  architecture decisions with conflict surfacing, as a Rules Forge extension.
- **[Upgrade Pilot](./tools/upgrade-pilot/)** — evidence packet over incumbent bump PRs:
  parsed breaking changes, export diffs, affected call sites, rollback notes.
- **[Docs Reality](./tools/docs-reality/)** — documentation drift checker (Node, zero
  dependencies) comparing documented commands/files/flags/config against the tree,
  with minimal, evidence-backed corrections and JSON/Markdown reports.
- **[LazyCodex Model Policy](./tools/lazycodex-model-policy/)** — keeps LazyCodex subagents
  on an explicit model/reasoning policy even when LazyCodex rewrites its config.
  Install (requires [LazyCodex](https://github.com/code-yeongyu/lazycodex) in Codex):
  `node tools/lazycodex-model-policy/scripts/install.mjs --help` shows usage.
- **[DictateFlow](./tools/dictateflow/)** — formats dictated notes into agent-ready Markdown
  (bug report / ticket / agent prompt templates) with deterministic rules; optional local
  whisper-compatible engine invocation, no cloud processing.
- **[IndieErrors](./tools/indieerrors/)** — flat self-hosted error tracking: Sentry-SDK envelope
  ingestion (errors only), fingerprint grouping in local SQLite, no per-event meter, and
  agent-ready Markdown issue packets.
- **[TimeLedger](./tools/timeledger/)** — local-first dev-time ledger: editor heartbeats,
  manual entries, and agent-session time from local logs, reported per project/client with
  CSV export for invoicing; full history stays local.
- **[SpendLedger](./tools/spendledger/)** — cross-harness agent spend accounting: Claude Code
  and Codex log tokens by project, estimated costs from an editable price table, budgets with
  warn/over alerts; unknown models counted separately, never silently priced.
- **[PinWatch](./tools/pinwatch/)** — pins installed skills/MCP servers (hashes + capability
  manifest) and reports silent drift — new scripts, hosts, env vars, commands — until re-accepted.
- **[SafeSample](./tools/safesample/)** — anonymised database snapshots an agent may safely
  touch: PII profiling, deterministic FK-consistent masking, residual verification, and a
  proof note that lists unverified columns honestly (SQLite engine in v0.1).
- **[BugBundle](./tools/bugbundle/)** — turns a human browser bug report (capture snippet:
  URL, viewport, console errors, failed requests, clicked element) into a local agent-ready
  bundle folder with secrets scrubbed.
- **[EnvVault](./tools/envvault/)** — secret-blind .env access for agents: structure-only
  view, sealed values, inject-without-printing command runner with redaction and access log.
- **[shared](./tools/shared/)** — shared primitives (redaction, fingerprints, approval
  tokens) used by safe-exec, db-safechange and repro-proof. Library only; no skill.

Try one end-to-end (Docs Reality against its deliberately stale fixture):

```bash
node tools/docs-reality/scripts/docs-reality.mjs --root tools/docs-reality/tests/fixtures/stale-sample
```

## Skills

Install any row with `npx skills add WolfMarkTools/WolfMark-Lab -s <name> -y --full-depth`
(all rows also install together with the `--all` command above). For example,
Docs Reality installs with:

```bash
npx skills add WolfMarkTools/WolfMark-Lab -s docs-reality -y --full-depth
```

| Skill | Use it when |
|---|---|
| [semantic-verify](./skills/semantic-verify/SKILL.md) | checking a change with the repo's real checks and structured evidence |
| [change-guardian](./skills/change-guardian/SKILL.md) | working in a shared/dirty tree; separating agent changes from user work |
| [safe-exec](./skills/safe-exec/SKILL.md) | before destructive-looking shell commands (delete, git wipe, DB, secrets) |
| [db-safechange](./skills/db-safechange/SKILL.md) | before running agent-authored SQL/migrations |
| [release-captain](./skills/release-captain/SKILL.md) | preparing a release and needing a preflight packet before publishing |
| [repro-proof](./skills/repro-proof/SKILL.md) | turning a CI/local failure into a proven reproduction before fixing |
| [reviewtrace](./skills/reviewtrace/SKILL.md) | filtering tool findings into a short, evidence-backed review |
| [context-budget](./skills/context-budget/SKILL.md) | many always-on tools/MCP servers; context cost and retry discipline |
| [ui-proof](./skills/ui-proof/SKILL.md) | UI acceptance needs browser evidence, not just HTTP 200 |
| [contract-proof](./skills/contract-proof/SKILL.md) | webhook/API integration correctness (signatures, replay, raw body) |
| [cold-case](./skills/cold-case/SKILL.md) | before re-proposing an approach that may already have been rejected |
| [repomap](./skills/repomap/SKILL.md) | onboarding to an unfamiliar repository within a small context budget |
| [adr-governance](./skills/adr-governance/SKILL.md) | checking a change against recorded architecture decisions for its paths |
| [upgrade-pilot](./skills/upgrade-pilot/SKILL.md) | reviewing a dependency bump for breakages before editing code |
| [docs-reality](./skills/docs-reality/SKILL.md) | checking docs against the tree and fixing drift minimally |
| [evidence-before-completion](./skills/evidence-before-completion/SKILL.md) | before claiming work is complete, fixed, passing, or ready to ship |
| [respect-explicit-boundaries](./skills/respect-explicit-boundaries/SKILL.md) | before crossing any explicit user boundary or approval line |
| [lazycodex-model-policy](./tools/lazycodex-model-policy/skills/lazycodex-model-policy/SKILL.md) | installing/inspecting the LazyCodex model policy (Codex only) |
| [envvault](./skills/envvault/SKILL.md) | running/testing an app whose .env secrets must stay out of agent context |
| [bugbundle](./skills/bugbundle/SKILL.md) | a human reported a browser bug vaguely and it needs an agent-ready bundle |
| [safesample](./skills/safesample/SKILL.md) | before giving an agent a copy of a real database |
| [pinwatch](./skills/pinwatch/SKILL.md) | before trusting an installed skill/MCP server again after time has passed |
| [spendledger](./skills/spendledger/SKILL.md) | checking actual agent spend across harnesses/projects, or before a long run |
| [timeledger](./skills/timeledger/SKILL.md) | accounting for billable time including agent prompting/reviewing time |
| [indieerrors](./skills/indieerrors/SKILL.md) | fixing a production error with an agent packet instead of a metered dashboard |
| [dictateflow](./skills/dictateflow/SKILL.md) | turning dictated bug reports/tickets/prompts into structured agent-ready notes |

## Development

Run every tool test suite (Python + Node):

```bash
bash scripts/test-all.sh
```

CI runs the same command on every push and pull request.

## Licence

MIT — see [LICENSE](./LICENSE).
