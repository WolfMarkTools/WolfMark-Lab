---
name: spendledger
description: Use when checking what coding agents have actually spent across harnesses and projects, or before a long autonomous run; reports token usage by project with estimated cost and budget alerts.
---

# SpendLedger

Before a long run (or after a surprising bill), account for agent spend across every local harness in one view — vendor dashboards only ever show their own slice.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/spendledger"
```

Python 3.10+ standard library only — no `pip install` needed. It reads local logs under `~/.claude/projects` and `~/.codex/sessions` by default.

## Usage

```bash
python3 ~/wolfmark-lab/tools/spendledger/spendledger.py report --days 30
python3 ~/wolfmark-lab/tools/spendledger/spendledger.py budget alpha 50
python3 ~/wolfmark-lab/tools/spendledger/spendledger.py alerts --days 30   # exit 1 if any project is over
```

```python
from spendledger import collect, aggregate, evaluate_budgets, load_budgets
report = aggregate(collect("~/.claude/projects", "~/.codex/sessions"), days=30)
print(report["total_est_cost_usd"], "USD estimated;", report["unknown_cost_events"], "events unpriced")
print(evaluate_budgets(report, load_budgets("spendledger-budgets.json")))
```

## Worked example

Expected: `report` lists projects with token totals and estimated cost, plus a separate count of unpriced events. `alerts` prints per-project ok/warn/over rows (warn at ≥80% of budget, over at ≥100%) and exits 1 when anything is over.

## Limits

- Costs are estimates from a built-in price table; verify current vendor prices and adjust `DEFAULT_PRICES` in `spendledger.py`. Token counts are exact counts of what the logs record.
- Unknown-model events are excluded from dollar totals but counted — never present an estimate as a bill.
- Harness log formats change; parsers skip unrecognised lines, so a format change can undercount. Re-check totals against a vendor dashboard if a number looks too good.
- Local logs only: API usage from scripts or other machines is out of view.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/spendledger -v
```
