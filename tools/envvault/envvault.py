"""EnvVault: secret-blind environment access for coding agents.

Splits a project's .env into two parts:
- a structure view an agent may read freely (key names, value kinds,
  redacted examples), and
- a sealed values store the agent never sees.

Commands run through run_command(), which injects real values into the
child process environment, redacts secret-shaped output before the
agent sees it, and appends an access log naming key names (never
values) per invocation.

Sealing uses PBKDF2-HMAC-SHA256 key derivation from a local keyfile
plus an HMAC-counter stream cipher with an HMAC integrity tag, all from
the Python standard library. This is honest local-tool cryptography,
not a managed KMS: anyone with both the keyfile and the sealed file
can read the values. Protect the keyfile like the .env itself.
Stdlib only.
"""
import argparse, base64, hashlib, hmac, json, os, re, subprocess, sys, time
from pathlib import Path as _Path
_shared_dir = _Path(__file__).resolve().parent.parent / "shared"
if _shared_dir.exists() and str(_shared_dir) not in sys.path: sys.path.insert(0, str(_shared_dir))
try:
    from wolfmark_core import redact as _shared_redact
except Exception:  # pragma: no cover - standalone copy fallback
    _SECRET_RE = re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization)\s*[:=]\s*\S+")
    def _shared_redact(text, env=None):
        text = _SECRET_RE.sub(lambda m: m.group(1) + "=<redacted>", text or "")
        for v in (env or {}).values():
            if v and len(str(v)) >= 6: text = text.replace(str(v), "<redacted>")
        return text

_SECRET_NAME_RE = re.compile(r"(SECRET|TOKEN|PASSWORD|PASSWD|CREDENTIAL|PRIVATE|API[_-]?KEY|ACCESS[_-]?KEY|AUTH)", re.I)
_ASSIGN_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(.*)$")

def parse_env(text):
    """Parse .env text into [{key, value, kind}]; comments/blanks skipped.
    Quotes are stripped for double/single quoted values. No expansion."""
    out = []
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"): continue
        m = _ASSIGN_RE.match(line)
        if not m: continue
        key, raw = m.group(1), m.group(2).strip()
        if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'": raw = raw[1:-1]
        out.append({"key": key, "value": raw, "kind": classify_value(key, raw)})
    return out

def classify_value(key, value):
    if _SECRET_NAME_RE.search(key): return "secret"
    v = value or ""
    if re.fullmatch(r"(true|false|yes|no|on|off)", v, re.I): return "bool"
    if re.fullmatch(r"-?\d+", v): return "int"
    if re.fullmatch(r"-?\d+\.\d+", v): return "float"
    if re.match(r"^(https?|postgres(?:ql)?|mysql|redis|amqp|smtp)://", v): return "url"
    if "@" in v and "." in v.split("@")[-1]: return "email"
    if re.fullmatch(r"[A-Za-z0-9_.-]+(?::\d+)?", v) and (":" in v): return "endpoint"
    if v == "": return "empty"
    return "text"

def structure_view(entries):
    """Agent-safe view: names + kinds + redacted examples. Never values
    for secret-kind keys; other kinds show a short example."""
    view = []
    for e in entries:
        item = {"key": e["key"], "kind": e["kind"]}
        if e["kind"] == "secret":
            item["example"] = "<redacted>"; item["readable_by_agent"] = False
        elif e["kind"] == "empty":
            item["example"] = ""; item["readable_by_agent"] = True
        else:
            ex = re.sub(r"(://[^:/@]+):[^/@]+@", r"\1:<redacted>@", e["value"])  # hide URL passwords
            item["example"] = (ex[:24] + "…") if len(ex) > 24 else ex
            item["readable_by_agent"] = True
        view.append(item)
    return view

def _derive(key_bytes, salt):
    return hashlib.pbkdf2_hmac("sha256", key_bytes, salt, 200_000, dklen=32)

def _stream_xor(key, nonce, data):
    out = bytearray()
    counter = 0
    while len(out) < len(data):
        block = hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        out.extend(b ^ block[i] for i, b in enumerate(data[len(out):len(out) + 32]))
        counter += 1
    return bytes(out[:len(data)])

def seal(values, key_bytes):
    salt, nonce = os.urandom(16), os.urandom(16)
    key = _derive(key_bytes, salt)
    plain = json.dumps(values, sort_keys=True).encode()
    ct = _stream_xor(key, nonce, plain)
    tag = hmac.new(key, b"envvault-v1" + nonce + ct, hashlib.sha256).digest()
    return {"version": 1, "salt": base64.b64encode(salt).decode(), "nonce": base64.b64encode(nonce).decode(),
            "ciphertext": base64.b64encode(ct).decode(), "tag": base64.b64encode(tag).decode()}

def unseal(sealed, key_bytes):
    salt = base64.b64decode(sealed["salt"]); nonce = base64.b64decode(sealed["nonce"])
    ct = base64.b64decode(sealed["ciphertext"]); tag = base64.b64decode(sealed["tag"])
    key = _derive(key_bytes, salt)
    expect = hmac.new(key, b"envvault-v1" + nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expect): raise ValueError("sealed store integrity check failed (wrong key or tampered file)")
    return json.loads(_stream_xor(key, nonce, ct).decode())

def generate_keyfile(path):
    p = _Path(path)
    if p.exists(): raise FileExistsError(f"keyfile already exists: {path}")
    p.write_bytes(os.urandom(32))
    os.chmod(path, 0o600)
    return path

class Vault:
    """Values sealed at rest; structure view + inject-only access for agents."""
    def __init__(self, values, key_bytes=None):
        self._values = dict(values); self._key = key_bytes
    @classmethod
    def from_env_text(cls, text, key_bytes):
        return cls({e["key"]: e["value"] for e in parse_env(text)}, key_bytes)
    @classmethod
    def load(cls, sealed_path, keyfile_path):
        key = _Path(keyfile_path).read_bytes()
        sealed = json.loads(_Path(sealed_path).read_text())
        return cls(unseal(sealed, key), key)
    def save(self, sealed_path):
        if not self._key: raise ValueError("cannot seal without key bytes")
        _Path(sealed_path).write_text(json.dumps(seal(self._values, self._key), indent=1))
        return sealed_path
    def keys(self): return sorted(self._values)
    def structure(self):
        return structure_view([{"key": k, "value": v, "kind": classify_value(k, v)} for k, v in sorted(self._values.items())])
    def set(self, key, value): self._values[key] = value
    def redact(self, text):
        out = _shared_redact(text or "", self._values)
        # Shared redaction skips values under six characters; vault secrets
        # get no such exemption — literal-replace every nonempty value,
        # longest first so overlapping values cannot leave fragments.
        for v in sorted((str(x) for x in self._values.values() if x), key=len, reverse=True):
            out = out.replace(v, "<redacted>")
        return out

    def run_command(self, argv, log_path=None, extra_env=None):
        """Run argv with values injected (never printed by EnvVault).
        Output is redacted; the access log records key names only."""
        env = {**os.environ, **self._values, **(extra_env or {})}
        p = subprocess.run(list(argv), capture_output=True, text=True, env=env, timeout=120)
        record = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                  "argv": [self.redact(str(a)) for a in argv],
                  "keys_injected": self.keys(), "exit_code": p.returncode}
        if log_path: _Path(log_path).open("a").write(json.dumps(record) + "\n")
        # Redact the full stderr first, then truncate: truncating first
        # would leave a secret suffix straddling the cut unredacted.
        return {**record, "stdout": self.redact(p.stdout), "stderr": self.redact(p.stderr)[-2000:]}

def main(argv=None):
    ap = argparse.ArgumentParser(prog="envvault", description="Secret-blind .env access for agents.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init"); p_init.add_argument("--env", default=".env"); p_init.add_argument("--out", default=".env.vault"); p_init.add_argument("--key", default=".envvault.key")
    p_st = sub.add_parser("structure"); p_st.add_argument("--sealed", default=".env.vault"); p_st.add_argument("--key", default=".envvault.key")
    p_set = sub.add_parser("set"); p_set.add_argument("key"); p_set.add_argument("value"); p_set.add_argument("--sealed", default=".env.vault"); p_set.add_argument("--key", dest="keyfile", default=".envvault.key")
    p_run = sub.add_parser("run"); p_run.add_argument("--sealed", default=".env.vault"); p_run.add_argument("--key", default=".envvault.key"); p_run.add_argument("--log", default=".envvault.log"); p_run.add_argument("argv", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    if args.cmd == "init":
        generate_keyfile(args.key)
        v = Vault.from_env_text(_Path(args.env).read_text(), _Path(args.key).read_bytes())
        v.save(args.out)
        print(json.dumps({"sealed": args.out, "keys": v.keys(), "structure": v.structure()}, indent=1)); return 0
    v = Vault.load(args.sealed, args.keyfile if args.cmd == "set" else args.key)
    if args.cmd == "structure": print(json.dumps(v.structure(), indent=1)); return 0
    if args.cmd == "set": v.set(args.key, args.value); v.save(args.sealed); print(json.dumps({"set": args.key})); return 0
    if args.cmd == "run":
        cmd = args.argv[1:] if args.argv and args.argv[0] == "--" else args.argv
        if not cmd: ap.error("run requires a command after --")
        r = v.run_command(cmd, log_path=args.log)
        sys.stdout.write(r["stdout"]); sys.stderr.write(r["stderr"])
        print(json.dumps({"exit_code": r["exit_code"], "keys_injected": r["keys_injected"]})); return r["exit_code"]
    return 0

if __name__ == "__main__": raise SystemExit(main())
