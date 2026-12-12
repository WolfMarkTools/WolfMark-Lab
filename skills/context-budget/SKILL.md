---
name: context-budget
description: Use when an agent session carries many always-on tools or MCP servers, when context/token cost is a concern, or when you need bounded retries instead of silent loops.
---

# Context Budget

You want an inventory of tool/schema footprint and the smallest relevant tool subset for a task — advisory only.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/context-budget:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from context_budget import inventory, recommend, RetryBudget
servers = [{'name': 'github', 'tools': [{'name': 'create_issue', 'description': 'Open a GitHub issue'}]}]
print(recommend('create github issue', servers, 10000)['selected'])
b = RetryBudget(max_attempts=2); b.record_failure('lint failed', 100)
print(b.allow_retry())
```

## Worked example

```python
from context_budget import RetryBudget
b = RetryBudget(max_attempts=2)
b.record_failure('lint failed', 100); print('retry:', b.allow_retry())
b.record_failure('lint failed again', 100)
print('retry:', b.allow_retry(), '|', b.stop_reason())
```

Expected: irrelevant tools are itemised as candidates to disable by hand; retry budgets stop at the limit and surface the diagnosis history.

## Limits

- Token estimates are a characters/4 heuristic, not a host tokenizer.
- Advisory only: it never mutates agent/host configuration.
- Fewer tokens is not better outcomes — compare task success before claiming a saving.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/context-budget -v
```
