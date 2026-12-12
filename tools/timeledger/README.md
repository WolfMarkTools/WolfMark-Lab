# TimeLedger

A local-first time ledger for developers that credits agent work. Editor heartbeats (one CLI call any editor plugin can make), manual minute entries, and agent-session time derived from local Claude Code/Codex log timestamps all land in one JSONL store you own. Reports group minutes by project and client with CSV export for invoicing. Full history is yours by default — the data needed to bill a client is never behind a one-week free-tier window.

## Install

No install step: Python 3.10+ standard library only, from a WolfMark-Lab checkout. Default store: `~/.local/share/timeledger/events.jsonl` (override with `--store`).

## Usage

Record editor activity (wire this into your editor's save/focus hooks; shown with explicit timestamps):

```bash
python3 tools/timeledger/timeledger.py heartbeat --project alpha --client Acme --file src/app.py
python3 tools/timeledger/timeledger.py heartbeat --project alpha --client Acme --file src/app.py
```

Log work done away from the keyboard, and credit agent sessions from local logs:

```bash
python3 tools/timeledger/timeledger.py log --project alpha --minutes 45 --client Acme --note "client call"
python3 tools/timeledger/timeledger.py ingest-agents
```

Report and export for invoicing:

```bash
python3 tools/timeledger/timeledger.py report
python3 tools/timeledger/timeledger.py report --csv time-report.csv
```

As a library:

```python
from timeledger import heartbeat, log_minutes, report, load_events
heartbeat("events.jsonl", "alpha", client="Acme")
log_minutes("events.jsonl", "alpha", 30, client="Acme")
print(report(load_events("events.jsonl")))
```

## Tests

```bash
python3 -m unittest discover -s tools/timeledger -v
```

## Version and licence

Version 0.1.0 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

- Heartbeat-derived minutes cap each gap at 15 minutes so idle time is not billed as work; agent-derived minutes cap gaps at 2 minutes. Both caps are heuristics — tune `HEARTBEAT_GAP_CAP_MIN` / `AGENT_GAP_CAP_MIN` in `timeledger.py` if your working rhythm differs.
- Editor coverage is bring-your-own-hook in v0.1: the CLI is the contract (`heartbeat` per save/focus event), and shipping 100 editor plugins is deliberately out of scope.
- Agent ingestion reads timestamps and working directories from local Claude Code/Codex logs. Format changes in those logs can undercount until parsers are updated; ingested rows are marked `agent sessions (derived)` in their note.
- One store per machine; no sync, no team dashboards in v0.1.
