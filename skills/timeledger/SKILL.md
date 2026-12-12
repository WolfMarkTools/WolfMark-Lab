---
name: timeledger
description: Use when accounting for billable developer time across projects/clients, especially time spent prompting, reviewing, and waiting on coding agents that keystroke-based trackers miss; local-first ledger with agent-session ingestion and CSV invoicing reports.
---

# TimeLedger

Bill for the work you actually did — including the time your agent spent working while you reviewed. Keep the ledger local; the history you invoice from should not expire.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/timeledger"
```

Python 3.10+ standard library only — no `pip install` needed. Default store: `~/.local/share/timeledger/events.jsonl`.

## Usage

```bash
python3 ~/wolfmark-lab/tools/timeledger/timeledger.py heartbeat --project alpha --client Acme
python3 ~/wolfmark-lab/tools/timeledger/timeledger.py log --project alpha --minutes 45 --client Acme
python3 ~/wolfmark-lab/tools/timeledger/timeledger.py ingest-agents
python3 ~/wolfmark-lab/tools/timeledger/timeledger.py report --csv time-report.csv
```

```python
from timeledger import heartbeat, log_minutes, report, load_events
heartbeat("events.jsonl", "alpha", client="Acme")
print(report(load_events("events.jsonl")))
```

Wire `heartbeat` into editor save/focus hooks so editor time accrues without manual timers.

## Worked example

Expected: heartbeats 10 minutes apart credit 10 minutes; a 3-hour gap credits only the 15-minute cap; `report` shows totals by project/client with editor/agent/manual breakdown; `--csv` writes an invoice-ready file with the same columns.

## Limits

- Gap caps are heuristics (15 min heartbeats, 2 min agent gaps). Idle-but-present time beyond a cap is not credited.
- Agent ingestion depends on local log formats; if totals look far too low, check the logs were parsed rather than assuming zero work.
- Editor plugins are bring-your-own-hook in v0.1 — the `heartbeat` CLI is the integration contract.
- Never invent minutes to fill a report. If a source is missing, report the gap.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/timeledger -v
```
