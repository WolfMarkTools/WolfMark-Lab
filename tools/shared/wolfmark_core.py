"""Shared primitives for WolfMark-Lab tools: secret redaction, content
fingerprints, and HMAC approval tokens. Single implementation used by
safe-exec, db-safechange and repro-proof (previously copied per tool).

Token formats (stable, tool-visible):
- timed token:  "<fingerprint>.<expiry_epoch>.<hmac>"  (safe-exec approvals)
- plain token:  "<fingerprint>.<hmac>"                 (db-safechange acks, prefixed by caller)
Fingerprints are sha256(subject) truncated to 16 hex chars.
"""
import hashlib, hmac, re, time

_SECRET_RE = re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization)\s*[:=]\s*\S+")

def redact(text, env=None):
    """Replace secret-looking assignments and known env values with <redacted>."""
    text = _SECRET_RE.sub(lambda m: m.group(1) + "=<redacted>", text or "")
    for v in (env or {}).values():
        if v and len(str(v)) >= 6:
            text = text.replace(str(v), "<redacted>")
    return text

def sha_fingerprint(subject):
    return hashlib.sha256(str(subject).encode()).hexdigest()[:16]

def hmac_hex(key, message):
    return hmac.new(str(key).encode(), str(message).encode(), hashlib.sha256).hexdigest()

# ---- timed tokens (digest-scoped, expiring; single-use enforced by caller) ----
def timed_token(key, subject, expires_at):
    fp = sha_fingerprint(subject)
    return f"{fp}.{int(expires_at)}.{hmac_hex(key, f'{fp}:{int(expires_at)}')}"

def verify_timed_token(key, token, subject, now=None):
    if not token: return False
    try: fp, exp, sig = token.split(".")
    except Exception: return False
    if fp != sha_fingerprint(subject): return False
    if now is None: now = time.time()
    if now > int(exp): return False
    return hmac.compare_digest(sig, hmac_hex(key, f"{fp}:{exp}"))

# ---- plain tokens (no expiry; caller adds any prefix/semantics) ----
def plain_token(key, subject):
    fp = sha_fingerprint(subject)
    return f"{fp}.{hmac_hex(key, fp)}"

def verify_plain_token(key, token, subject):
    if not token: return False
    return hmac.compare_digest(token, plain_token(key, subject))
