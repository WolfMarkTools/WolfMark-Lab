# SpendLedger

Cross-harness agent spend accounting with budgets. SpendLedger reads your local Claude Code and Codex session logs, normalises token usage per project/model/day, estimates cost from a built-in price table, and evaluates per-project monthly budgets (ok / warn at 80% / over at 100%). Tokens are always counted exactly; costs are estimates and labelled as such, and events from unknown models are counted separately instead of being silently dropped or priced by guesswork. Everything stays on your machine.

## Install

No install step: Python 3.10+ standard library only, from a WolfMark-Lab checkout. By default it reads `~/.claude/projects` and `~/.codex/sessions`; override with `--claude-dir` / `--codex-dir`.

## Usage

Report the last 30 days by project:

```bash
python3 tools/spendledger/spendledger.py report --days 30
```

Set a monthly budget and check alerts (exit code 1 when any project is over budget). Budgets are judged on the current calendar month, not the rolling `--days` report window:

```bash
python3 tools/spendledger/spendledger.py budget alpha 50
python3 tools/spendledger/spendledger.py alerts --days 30
```

As a library:

```python
from spendledger import collect, aggregate, evaluate_budgets, load_budgets
events = collect("~/.claude/projects", "~/.codex/sessions")
report = aggregate(events, days=30)
print(report["total_est_cost_usd"], report["unknown_cost_events"])
print(evaluate_budgets(report, load_budgets("spendledger-budgets.json")))
```

## Tests

```bash
python3 -m unittest discover -s tools/spendledger -v
```

## Version and licence

Version 0.1.1 — see `CHANGELOG.md`. Licence: MIT (see the repository-root `LICENSE`).

## Limits

- Costs are estimates. The built-in price table is a starting point — verify current vendor pricing and adjust `DEFAULT_PRICES` in `spendledger.py` for your models. Unknown models contribute tokens, not dollars.
- Log formats change between harness versions. Parsers skip malformed lines and unrecognised shapes rather than failing, which means a format change can silently undercount until the parser is updated.
- Project attribution uses the recorded working directory. Monorepos and symlinked paths can split one project across rows; rename projects in your budget file to match one row each.
- This accounts for token usage visible in local logs. API-key usage made from scripts or other machines is not included.
