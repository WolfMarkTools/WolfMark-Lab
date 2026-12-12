"""Safe Exec spike: portable destructive-action policy engine.

Classifies shell commands, applies allow/deny/ask policy, issues
short-lived scoped approval tokens, redacts secrets in audit output.
Explicit deny cannot be overridden by an approval token (no silent
escalation past an earlier prohibition). Stdlib only; this is a policy
wrapper, not an OS sandbox -- say so in reports.
"""
import json, os, re, shlex, subprocess, time
import sys as _sys
from pathlib import Path as _Path
_shared = _Path(__file__).resolve().parent.parent / "shared"
if _shared.exists() and str(_shared) not in _sys.path: _sys.path.insert(0, str(_shared))
from wolfmark_core import sha_fingerprint as _fingerprint, redact, timed_token, verify_timed_token

CLASS_PATTERNS = [
    ("destructive-filesystem", r"\brm\s+-[a-z]*r[a-z]*f|\brm\s+-[a-z]*f[a-z]*r|\brmdir\b.*/|:\(\)\s*\{"),
    ("destructive-git", r"git\s+(reset\s+--hard|clean\s+-[a-z]*[fdx]|push\s+.*--force|checkout\s+\.|restore\s+\.)"),
    ("database-destructive", r"\b(drop\s+table|truncate\s+table|delete\s+from\s+\w+\s*(;|$)|drop\s+database)\b|prisma\s+migrate\s+reset|terraform\s+destroy"),
    ("secret-sensitive", r"\bcat\s+.*\.env\b|\bprintenv\b|\benv\s*\|.*secret|id_rsa|\.pem\b"),
    ("network-exfiltration", r"curl\b[^|]*\|\s*(sh|bash)|wget\b[^|]*-O-\s*\|.*sh|\bnc\s+\S+\s+\d+"),
    ("production", r"\b(prod|production|live)\b"),
]

def _expand(cmd, env):
    env = env or os.environ
    def rep(m):
        name = m.group(1) or m.group(2)
        return env.get(name, f"${{{name}}}")  # unresolved stays visible
    out = re.sub(r"\$\{(\w+)\}|\$(\w+)", rep, cmd)
    out = out.replace("~", env.get("HOME", "~"))
    return out

def classify(cmd, env=None):
    expanded = _expand(cmd, env)
    classes = [name for name, pat in CLASS_PATTERNS if re.search(pat, expanded, re.I)]
    unresolved = bool(re.search(r"\$\{\w+\}|\$\w+", _expand(cmd, {})) and "${" in expanded or "$" in expanded and re.search(r"\$[A-Z_]+", expanded))
    segments = [s.strip() for s in re.split(r"&&|\|\||;", expanded) if s.strip()]
    return {"expanded": expanded, "classes": classes, "segments": segments,
            "unresolved_expansion": unresolved and bool(re.search(r"\$[A-Za-z_{]", " ".join(segments)) and any("$" in s for s in segments))}

class Policy:
    """rules: [{name, classes:[...] or '*', decision: allow|deny|ask}] Deny wins; ask needs token."""
    def __init__(self, rules, key="spike-policy-key"):
        self.rules = rules; self.key = key; self._used_tokens = set()

    def issue_token(self, command, ttl=120, now=None):
        now = time.time() if now is None else now
        fp = _fingerprint(command)
        return {"token": timed_token(self.key, command, now + ttl), "fingerprint": fp, "expires": now + ttl}

    def _valid_token(self, token, command):
        if not token or token in self._used_tokens: return False
        if not verify_timed_token(self.key, token, command): return False
        self._used_tokens.add(token); return True

    def decide(self, command, token=None, env=None):
        info = classify(command, env)
        classes = set(info["classes"])
        matched = []
        for r in self.rules:
            if r.get("classes") == "*" or classes & set(r.get("classes", [])):
                matched.append(r)
        fingerprint = _fingerprint(command)
        audit = {"command_fingerprint": fingerprint, "classes": sorted(classes),
                 "expanded": info["expanded"], "unresolved_expansion": info["unresolved_expansion"]}
        deny = [r for r in matched if r["decision"] == "deny"]
        if deny:  # approval can never override explicit deny
            return {**audit, "decision": "deny", "reason": f"denied by rule {deny[0]['name']}",
                    "rule": deny[0]["name"]}
        asks = [r for r in matched if r["decision"] == "ask"]
        if asks or info["unresolved_expansion"]:
            if self._valid_token(token, command):
                return {**audit, "decision": "allow", "reason": "valid scoped approval token",
                        "rule": asks[0]["name"] if asks else "unresolved-expansion"}
            return {**audit, "decision": "ask", "reason": "high-risk or unresolved expansion; explicit approval required",
                    "rule": asks[0]["name"] if asks else "unresolved-expansion"}
        return {**audit, "decision": "allow", "reason": "no deny/ask rule matched", "rule": None}

    def run(self, command, token=None, env=None, runner=None):
        d = self.decide(command, token=token, env=env)
        record = {k: d[k] for k in ("decision", "reason", "rule", "classes", "command_fingerprint")}
        record["audit_command"] = redact(d["expanded"], env)
        if d["decision"] != "allow":
            return {**record, "executed": False, "exit_code": None}
        if runner is None:
            # shell=True is required here: this spike wraps shell command strings
            # *after* policy decides allow (incl. chaining). Tests run only `echo`.
            p = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60, env={**os.environ, **(env or {})})
            return {**record, "executed": True, "exit_code": p.returncode,
                    "stdout": redact(p.stdout, env), "stderr_tail": redact(p.stderr[-500:], env)}
        return {**record, "executed": True, "exit_code": runner(command)}

DEFAULT_POLICY = Policy([
    {"name": "never-catastrophic-fs", "classes": ["destructive-filesystem"], "decision": "deny"},
    {"name": "never-git-wipe", "classes": ["destructive-git"], "decision": "deny"},
    {"name": "ask-db", "classes": ["database-destructive"], "decision": "ask"},
    {"name": "ask-secrets", "classes": ["secret-sensitive"], "decision": "ask"},
    {"name": "ask-network-pipe", "classes": ["network-exfiltration"], "decision": "ask"},
])
