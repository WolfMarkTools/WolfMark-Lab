---
name: safe-exec
description: Use before running shell commands that might delete files, wipe git state, touch databases, read secrets, or pipe downloads into a shell, when you want an allow/deny/ask decision with a reason instead of guessing.
---

# Safe Exec

An agent (you) is about to execute a consequential command and a policy decision should come first.

## Install the tool

This skill is text-only guidance; the tool itself lives in the WolfMark-Lab repository:

```bash
git clone https://github.com/WolfMarkTools/WolfMark-Lab.git ~/wolfmark-lab
export PYTHONPATH="$HOME/wolfmark-lab/tools/safe-exec:$HOME/wolfmark-lab/tools/shared"
```

Python 3.10+ standard library only — no `pip install` needed. (Specific tools note any extra runtime in their Limits below.)

## Usage

```python
from safe_exec import DEFAULT_POLICY
print(DEFAULT_POLICY.decide('rm -rf /')['decision'])   # deny
print(DEFAULT_POLICY.decide('echo hello')['decision'])  # allow
tok = DEFAULT_POLICY.issue_token("psql -c 'DROP TABLE users'")
print(DEFAULT_POLICY.decide("psql -c 'DROP TABLE users'", token=tok['token'])['decision'])  # allow once
```

## Worked example

```python
from safe_exec import DEFAULT_POLICY
# Deny cannot be overridden by an approval token:
tok = DEFAULT_POLICY.issue_token('git reset --hard HEAD')['token']
print(DEFAULT_POLICY.decide('git reset --hard HEAD')['token'] if False else DEFAULT_POLICY.decide('git reset --hard HEAD', token=tok)['decision'])
# Scoped ask: token works once, for that exact command only:
pc = type(DEFAULT_POLICY)(DEFAULT_POLICY.rules, key=DEFAULT_POLICY.key)
cmd = "psql -c 'DROP TABLE users'"
t2 = pc.issue_token(cmd)['token']
print(pc.decide(cmd, token=t2)['decision'], pc.decide(cmd, token=t2)['decision'])
```

Expected: `rm -rf /` is denied outright; a database-destructive command needs a scoped, single-use approval token; an explicit deny cannot be overridden by any token.

## Limits

- String classification is bypassable (obfuscation, wrappers) — this is a policy seatbelt, not an OS/container sandbox.
- Hard enforcement needs a host hook: a Git pre-commit adapter ships in the repo and is proven; the Claude Code PreToolUse adapter is logic-tested but needs a live Claude Code install to prove end-to-end.
- Unresolved $VAR expansion asks for approval rather than guessing.

## Tests

```bash
python3 -m unittest discover -s ~/wolfmark-lab/tools/safe-exec -v
```
