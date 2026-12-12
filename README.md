# WolfMark Labs

Small, practical tools for making AI-assisted work more controllable.

## Tools

### WolfMarkDown

WolfMarkDown has moved to its dedicated repository: [WolfMarkTools/WolfMarkDown](https://github.com/WolfMarkTools/WolfMarkDown).

### [LazyCodex Model Policy](./tools/lazycodex-model-policy/)

Keep LazyCodex subagents on an explicit model and reasoning policy, even when LazyCodex updates
rewrite its agent configuration.

```bash
node tools/lazycodex-model-policy/scripts/install.mjs
```

The tool is a policy layer, not a replacement for [LazyCodex](https://github.com/code-yeongyu/lazycodex).
LazyCodex must already be installed in Codex.

### [Docs Reality](./tools/docs-reality/)

Compare documented commands, files, flags, configuration keys, packages and
workflows against repository reality, and propose minimal, evidence-backed
corrections. JSON and Markdown reports support CI and human review; an
[Agent Skill](./skills/docs-reality/SKILL.md) guides the fix-up.

```bash
node tools/docs-reality/scripts/docs-reality.mjs --format markdown
```

## Skills

Agent skills installable with [skills.sh](https://skills.sh).

List the available skills without installing:

```bash
npx skills add WolfMarkTools/WolfMark-Lab -l -y --full-depth
```

Install an individual skill (same mechanism for each skill below):

```bash
npx skills add WolfMarkTools/WolfMark-Lab -s <skill-name> -y --full-depth
```

### [Evidence Before Completion](./skills/evidence-before-completion/SKILL.md)

Stop coding agents claiming work is complete, fixed, passing, or ready
without evidence. The skill maps each common completion claim to the minimum
observation that earns it, expires receipts on the next material edit, and
requires final messages to separate verified results from unverified
assumptions, including what to report when full verification is not possible.
Works with any coding agent.

```bash
npx skills add WolfMarkTools/WolfMark-Lab -s evidence-before-completion -y --full-depth
```

### [Respect Explicit Boundaries](./skills/respect-explicit-boundaries/SKILL.md)

Keep explicit user boundaries in force until they are explicitly revoked.
A later ambiguous instruction is never treated as permission to cross an
earlier prohibition: when plausible readings require materially different
levels of authority, the skill requires acting inside the boundary and asking
before any step that would cross it. Covers merging, publishing, deploying,
deleting, spending, and other external-state or approval-gated actions.
Works with any coding agent.

```bash
npx skills add WolfMarkTools/WolfMark-Lab -s respect-explicit-boundaries -y --full-depth
```

### [Docs Reality](./skills/docs-reality/SKILL.md)

Check user and developer documentation against the repository before trusting
it, and fix drift with minimal, evidence-backed edits scoped to the affected
line or section. Valid references are never rewritten; agent-instruction files
stay with Rules Forge. Works with any coding agent.

```bash
npx skills add WolfMarkTools/WolfMark-Lab -s docs-reality -y --full-depth
```

### [LazyCodex Model Policy](./tools/lazycodex-model-policy/skills/lazycodex-model-policy/SKILL.md)

Install, inspect, customise, repair, or remove the LazyCodex model and
reasoning policy. Codex-only: [LazyCodex](https://github.com/code-yeongyu/lazycodex)
must already be installed in Codex. Installing the skill this way provides
the skill text; the do-it-for-you hook layer is installed through the Codex
plugin route described in the [tool README](./tools/lazycodex-model-policy/README.md).

```bash
npx skills add WolfMarkTools/WolfMark-Lab -s lazycodex-model-policy -y --full-depth
```

## License

WolfMark Lab is released under the [MIT License](./LICENSE).

## Tools in this repository

- `tools/shared/` — Shared core primitives
- `tools/semantic-verify/` — Semantic Verify
- `tools/change-guardian/` — Change Guardian
- `tools/safe-exec/` — Safe Exec
- `tools/db-safechange/` — DB SafeChange
- `tools/release-captain/` — Release Captain
- `tools/repro-proof/` — ReproProof
- `tools/reviewtrace/` — ReviewTrace
- `tools/context-budget/` — Context Budget
- `tools/ui-proof/` — UI Proof
- `tools/contract-proof/` — Contract Proof
- `tools/adr-governance/` — ADR Governance (Rules Forge extension)
- `tools/cold-case/` — Cold Case
- `tools/repomap/` — RepoMap (Rules Forge mode)
- `tools/upgrade-pilot/` — Upgrade Pilot
- `tools/docs-reality/` — Docs Reality (documentation drift checker)
