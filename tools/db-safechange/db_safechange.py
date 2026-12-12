"""DB SafeChange spike: offline preflight for agent-authored migrations.

Analyses SQL text + target URL (credentials always redacted), classifies
environment identity, blocks production-URL-as-shadow-DB misuse, requires
explicit acknowledgement for production/high-risk changes, and reports
rollback/compensation status. Never connects to any database.
Integrates with Safe Exec concepts via fingerprint-scoped ack tokens.
"""
import hashlib, hmac, re
import sys as _sys
from pathlib import Path as _Path
_shared = _Path(__file__).resolve().parent.parent / "shared"
if _shared.exists() and str(_shared) not in _sys.path: _sys.path.insert(0, str(_shared))
from wolfmark_core import hmac_hex
from urllib.parse import urlparse

DESTRUCTIVE = [
    ("drop-table", r"\bDROP\s+TABLE\b"),
    ("drop-column", r"\bDROP\s+COLUMN\b|\bALTER\s+TABLE\b[^;]*\bDROP\b"),
    ("truncate", r"\bTRUNCATE\s+TABLE\b"),
    ("delete-without-where", r"\bDELETE\s+FROM\s+\w+\s*(;|$)"),
    ("update-without-where", r"\bUPDATE\s+\w+\s+SET\b[^;]*?(;|$)"),
    ("drop-database", r"\bDROP\s+DATABASE\b"),
    ("reset-recreate", r"\bprisma\s+migrate\s+reset\b|DROP\s+SCHEMA\b"),
]
PROD_HINTS = ("prod", "production", "live")

def analyze_sql(sql):
    findings = []
    for name, pat in DESTRUCTIVE:
        # update/delete require no WHERE before statement end
        for m in re.finditer(pat, sql, re.I):
            stmt = sql[m.start(): sql.find(";", m.start()) + 1 if ";" in sql[m.start():] else len(sql)]
            if name.endswith("without-where") and re.search(r"\bWHERE\b", stmt, re.I):
                continue
            findings.append({"kind": name, "severity": "high", "evidence": stmt.strip()[:120]})
    if re.search(r"\bALTER\s+TABLE\b[^;]*\bTYPE\s+\w+", sql, re.I):
        findings.append({"kind": "column-type-change", "severity": "medium", "evidence": "ALTER column type"})
    return findings

def classify_env(url):
    """Environment identity WITHOUT credentials."""
    if not url:
        return {"environment": "unknown", "prod_like": False, "host": None, "database": None}
    p = urlparse(url)
    text = f"{p.hostname or ''} {p.path or ''}".lower()
    prod = any(h in text for h in PROD_HINTS)
    return {"environment": "production-like" if prod else "non-production",
            "prod_like": prod, "host": p.hostname, "database": (p.path or "").lstrip("/") or None,
            "scheme": p.scheme}

def redact_url(url):
    if not url: return url
    return re.sub(r"://[^@\s]+@", "://<redacted>@", url)

def fingerprint(sql, url):
    return hashlib.sha256(f"{redact_url(url)}\n{sql}".encode()).hexdigest()[:16]

class Acks:
    def __init__(self, key="spike-db-key"): self.key = key
    def issue(self, sql, url):
        fp = fingerprint(sql, url)
        return f"ACK.{fp}.{hmac_hex(self.key, fp)}"
    def valid(self, token, sql, url):
        if not token: return False
        fp = fingerprint(sql, url)
        return hmac.compare_digest(token, f"ACK.{fp}.{hmac_hex(self.key, fp)}")

def preflight(sql, url, ack_token=None, shadow_url=None, acks=None, backup_verified=False):
    acks = acks or Acks()
    env = classify_env(url)
    findings = analyze_sql(sql)
    destructive = any(f["severity"] == "high" for f in findings)
    report = {"target": redact_url(url), "environment": env, "findings": findings,
              "fingerprint": fingerprint(sql, url),
              "rollback": "required-compensating-plan" if destructive else "not-required-additive",
              "backup_verified": backup_verified}
    # shadow-DB misuse: a production URL supplied as the disposable/shadow target
    for label, u in (("target", url), ("shadow", shadow_url)):
        if u and classify_env(u)["prod_like"] and label == "shadow":
            report.update(verdict="block", reason="production-like URL used as shadow/disposable database target")
            return report
    if env["prod_like"] and (destructive or True):
        if not acks.valid(ack_token, sql, url):
            report.update(verdict="ack_required",
                          reason="production-like target requires explicit scoped acknowledgement (a general 'continue' is not approval)")
            return report
    if destructive and not backup_verified and env["prod_like"]:
        report.update(verdict="ack_required", reason="destructive change on production-like target without verified backup/PITR evidence")
        return report
    report.update(verdict="pass", reason="no blocking findings")
    return report
