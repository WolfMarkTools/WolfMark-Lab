"""Contract Proof spike: webhook signature fixtures + negative tests.

Generates reviewable happy-path AND negative cases (bad signature, tampered
raw body, missing signature, stale replay timestamp) from a provider spec,
with provenance. If provenance (source URL + docs version) is absent the
contract is reported UNRESOLVED -- behaviour is never invented from memory.
HMAC-SHA256 hex/base64, raw-body signing. Stdlib only.
"""
import base64, hashlib, hmac, json, time

def sign(raw: bytes, secret: str, encoding="hex") -> str:
    mac = hmac.new(secret.encode(), raw, hashlib.sha256)
    return mac.hexdigest() if encoding == "hex" else base64.b64encode(mac.digest()).decode()

def verify(raw: bytes, signature, secret: str, encoding="hex") -> bool:
    if not signature: return False
    return hmac.compare_digest(sign(raw, secret, encoding), signature)

def receiver(raw: bytes, headers: dict, secret: str, spec: dict, now=None) -> str:
    """Reference receiver implementing the spec; returns accept/reject reason."""
    now = time.time() if now is None else now
    sig = headers.get(spec["signature_header"])
    if not verify(raw, sig, secret, spec.get("encoding", "hex")):
        return "reject:bad-signature"
    tol = spec.get("tolerance_seconds")
    ts_hdr = spec.get("timestamp_header")
    if tol and ts_hdr:
        try:
            ts = int(headers.get(ts_hdr, ""))
        except Exception:
            return "reject:missing-timestamp"
        if abs(now - ts) > tol:
            return "reject:stale-replay"
    return "accept"

def generate_cases(spec: dict, secret="test-secret-do-not-use-in-prod", now=None):
    now = int(time.time()) if now is None else int(now)
    if not spec.get("source_url") or not spec.get("docs_version"):
        return {"status": "unresolved",
                "reason": "provider docs/version provenance missing; contract not invented",
                "cases": []}
    body = json.dumps(spec.get("sample_payload", {"id": "evt_1", "type": "ping"}), separators=(",", ":")).encode()
    enc = spec.get("encoding", "hex"); hdr = spec["signature_header"]
    good = sign(body, secret, enc)
    ts = {}
    if spec.get("tolerance_seconds") and spec.get("timestamp_header"):
        ts = {spec["timestamp_header"]: str(now)}  # fresh timestamp on signed cases; stale case overrides below
    cases = [
        {"name": "valid-accept", "body": body.decode(), "headers": {hdr: good, **ts}, "expect": "accept"},
        {"name": "invalid-signature-reject", "body": body.decode(), "headers": {hdr: "0" * len(good), **ts}, "expect": "reject"},
        {"name": "tampered-raw-body-reject", "body": body.decode() + " ", "headers": {hdr: good, **ts}, "expect": "reject"},
        {"name": "missing-signature-reject", "body": body.decode(), "headers": {**ts}, "expect": "reject"},
    ]
    if spec.get("tolerance_seconds") and spec.get("timestamp_header"):
        th = spec["timestamp_header"]
        cases.append({"name": "stale-replay-reject", "body": body.decode(),
                      "headers": {hdr: good, th: str(now - spec["tolerance_seconds"] - 9999)}, "expect": "reject"})
        cases.append({"name": "fresh-replay-accept", "body": body.decode(),
                      "headers": {hdr: good, th: str(now)}, "expect": "accept"})
    # provenance: secret is referenced by env-var name only, never embedded in generated fixtures beyond the test value name
    return {"status": "generated", "provider": spec.get("provider"),
            "provenance": {"source_url": spec["source_url"], "docs_version": spec["docs_version"]},
            "secret_env": spec.get("secret_env", "WEBHOOK_SECRET"), "cases": cases}

def run_cases(generated, receiver_fn):
    results = []
    for c in generated.get("cases", []):
        out = receiver_fn(c["body"].encode(), c["headers"])
        want = c["expect"]
        ok = (out == "accept") if want == "accept" else out.startswith("reject")
        results.append({"case": c["name"], "expected": want, "receiver": out, "pass": ok})
    return {"status": generated.get("status"), "provenance": generated.get("provenance"),
            "results": results, "all_pass": bool(results) and all(r["pass"] for r in results)}
