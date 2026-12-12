#!/usr/bin/env python3
"""Safe Exec -> Claude Code PreToolUse hook adapter.
Reads the hook JSON on stdin ({tool_name, tool_input:{command}}), runs
Policy.decide(), exits 2 (block, per Claude Code hooks) on deny/ask without
a valid token in SAFEEXEC_TOKEN, else exits 0. Logic tested with synthetic
payloads in prove_claude_hook.py; live Claude Code binary absent in sandbox.
"""
import json, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "safe-exec"))
from safe_exec import Policy

POLICY = Policy([
    {"name": "never-catastrophic-fs", "classes": ["destructive-filesystem"], "decision": "deny"},
    {"name": "never-git-wipe", "classes": ["destructive-git"], "decision": "deny"},
    {"name": "ask-db", "classes": ["database-destructive"], "decision": "ask"},
    {"name": "ask-secrets", "classes": ["secret-sensitive"], "decision": "ask"},
    {"name": "ask-network-pipe", "classes": ["network-exfiltration"], "decision": "ask"},
], key="spike-policy-key")

def evaluate(payload, token=""):
    tool = payload.get("tool_name", "")
    command = (payload.get("tool_input") or {}).get("command", "") if tool == "Bash" else ""
    if not command:
        return {"decision": "allow", "reason": "not a Bash command; hook has no opinion"}
    return POLICY.decide(command, token=token)

def main():
    payload = json.loads(sys.stdin.read() or "{}")
    import os
    d = evaluate(payload, token=os.environ.get("SAFEEXEC_TOKEN", ""))
    if d["decision"] != "allow":
        print(f"Safe Exec blocked ({d['decision']}, rule={d['rule']}): {d['reason']}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
