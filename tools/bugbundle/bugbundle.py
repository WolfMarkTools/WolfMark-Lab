"""BugBundle: turn a human bug-report capture into an agent-ready bundle.

Input is a capture dict (see capture.js — page URL, viewport, user
agent, console entries, failed network entries, clicked-element path,
reporter free text, optional steps, optional screenshot path). Output
is a local folder: bundle.md (written for a coding agent), bundle.json
(sanitized capture), and the screenshot copied in when provided.

Sanitization: secret-shaped assignments and known credential query
parameters are redacted from URLs and console text. This is a
practical scrub, not a guarantee — review bundle.json before sharing
outside the team. Stdlib only; no network, no accounts.
"""
import argparse, json, re, shutil, sys
from pathlib import Path as _Path
_shared = _Path(__file__).resolve().parent.parent / "shared"
if _shared.exists() and str(_shared) not in sys.path: sys.path.insert(0, str(_shared))
try:
    from wolfmark_core import redact as _shared_redact
except Exception:  # pragma: no cover
    _SRE = re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization)\s*[:=]\s*\S+")
    def _shared_redact(text, env=None): return _SRE.sub(lambda m: m.group(1) + "=<redacted>", text or "")

_CRED_PARAM_RE = re.compile(r"(?i)([?&](?:token|secret|api[_-]?key|access_token|session|auth|password)=)[^&\s]+")

def sanitize_url(url):
    return _CRED_PARAM_RE.sub(r"\1<redacted>", str(url or ""))

_AUTH_HEADER_RE = re.compile(r"(?i)\b(authorization)(\s*[:=]\s*)(?:(?:bearer|basic|token|digest)\s+)?[^\s,;]+")
_BEARER_RE = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{6,}")

def sanitize_text(text):
    # Full Authorization value first (scheme + credential): the shared
    # redactor only consumes the first word, which would leave the
    # actual credential after "Bearer" visible in both artifacts.
    out = _AUTH_HEADER_RE.sub(r"\1\2<redacted>", sanitize_url(text or ""))
    out = _BEARER_RE.sub(r"\1 <redacted>", out)
    return _shared_redact(out)

def _failed(network):
    out = []
    for n in network or []:
        status = n.get("status")
        if status == "unknown":
            continue  # zero-size timing is privacy masking, not a failure signal
        if status is None or (isinstance(status, int) and status >= 400):
            out.append(n)
    return out

def render_markdown(cap):
    lines = ["# Bug report bundle", ""]
    lines += [sanitize_text(cap.get("reporter_text") or cap.get("title") or "No description provided."), ""]
    lines += ["## Environment", ""]
    lines.append(f"- URL: {sanitize_url(cap.get('url', ''))}")
    vp = cap.get("viewport") or {}
    if vp: lines.append(f"- Viewport: {vp.get('width', '?')}×{vp.get('height', '?')}")
    if cap.get("user_agent"): lines.append(f"- User agent: {sanitize_text(cap['user_agent'])}")
    if cap.get("timestamp"): lines.append(f"- Captured: {cap['timestamp']}")
    if cap.get("app_version"): lines.append(f"- App version: {sanitize_text(str(cap['app_version']))}")
    lines.append("")
    lines += ["## Steps to reproduce", ""]
    steps = cap.get("steps") or []
    if steps:
        for i, s in enumerate(steps, 1): lines.append(f"{i}. {sanitize_text(str(s))}")
    else:
        lines.append("Not provided — inferred from the element and errors below; confirm before fixing.")
    el = cap.get("element") or {}
    if el.get("path"):
        lines += ["", f"Clicked element: `{sanitize_text(str(el['path']))}`" + (f" — “{sanitize_text(str(el.get('text', ''))[:120])}”" if el.get("text") else "")]
    console = cap.get("console") or []
    errors = [c for c in console if c.get("level") in ("error", "warning")]
    lines += ["", "## Console errors", ""]
    if errors:
        for c in errors[:20]: lines.append(f"- [{c.get('level')}] {sanitize_text(str(c.get('text', '')))}")
        if len(errors) > 20: lines.append(f"- …and {len(errors) - 20} more")
    else:
        lines.append("None captured.")
    failed = _failed(cap.get("network"))
    lines += ["", "## Failed requests", ""]
    if failed:
        for n in failed[:20]:
            lines.append(f"- {str(n.get('method', '?')).upper()} {sanitize_url(n.get('url', ''))} → {n.get('status', 'failed')}")
    else:
        lines.append("None captured.")
    lines += ["", "## First action for the fixing agent", "",
              "Reproduce from the steps/element above, then check the first console error; "
              "verify the fix in the browser before claiming it works.", ""]
    return "\n".join(lines)

def build_bundle(capture, out_dir, screenshot=None):
    """Write bundle.md/bundle.json (+ screenshot copy) into out_dir.
    Returns a summary dict. Raises FileNotFoundError for a missing screenshot."""
    out = _Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    cap = dict(capture)
    if screenshot:
        src = _Path(screenshot)
        if not src.exists(): raise FileNotFoundError(f"screenshot not found: {screenshot}")
        shutil.copyfile(src, out / ("screenshot" + src.suffix or ".png"))
    md = render_markdown(cap)
    (out / "bundle.md").write_text(md)
    def _clean(obj):
        if isinstance(obj, str): return sanitize_text(obj)
        if isinstance(obj, list): return [_clean(x) for x in obj]
        if isinstance(obj, dict): return {k: _clean(v) for k, v in obj.items()}
        return obj
    clean = _clean(cap)  # every string field scrubbed, incl. network URLs and steps
    (out / "bundle.json").write_text(json.dumps(clean, indent=1))
    return {"out_dir": str(out), "console_errors": len([c for c in cap.get("console") or [] if c.get("level") == "error"]),
            "failed_requests": len(_failed(cap.get("network"))),
            "screenshot": bool(screenshot), "markdown_bytes": len(md.encode())}

def main(argv=None):
    ap = argparse.ArgumentParser(prog="bugbundle", description="Build an agent-ready bug bundle from a capture JSON.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build"); p.add_argument("capture"); p.add_argument("--out", default="bug-bundle"); p.add_argument("--screenshot")
    args = ap.parse_args(argv)
    cap = json.loads(_Path(args.capture).read_text())
    print(json.dumps(build_bundle(cap, args.out, screenshot=args.screenshot), indent=1))
    return 0

if __name__ == "__main__": raise SystemExit(main())
