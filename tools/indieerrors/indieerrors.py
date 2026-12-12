"""IndieErrors: flat, self-hosted error tracking with agent issue packets.

Accepts Sentry-SDK-compatible envelopes (errors only) over HTTP or from
files, groups events into issues by a stable fingerprint (exception
type + normalised value + top frame), and stores them in local SQLite.
There is no per-event meter: retention is a simple day count you
control. Every issue exports as a Markdown packet a coding agent can
start from: exception chain with frames, breadcrumbs, release, and a
suggested first reproduction step.

Deliberately small: no APM, traces, logs, or session replay. The HTTP
server does not verify Sentry auth keys in v0.1 — run it on a trusted
network or behind your own proxy (see Limits). Stdlib only.
"""
import argparse, hashlib, json, re, sqlite3, threading, time, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path as _Path
from urllib.parse import urlparse

MAX_BODY = 5 * 1024 * 1024
MAX_DECOMPRESSED = 10 * 1024 * 1024

def _bounded_decompress(make_obj, data, part):
    """Streaming decompression that stops as soon as output exceeds
    MAX_DECOMPRESSED, instead of allocating the full expansion first
    (a 30 KB gzip bomb must not allocate tens of MB before rejection).
    Gzip inputs may contain concatenated members: decode every member,
    enforcing the cap across the combined output. Feeding is offset-
    based — each input byte is consumed once, never rescanned per
    member (many-member bodies stay linear, not quadratic)."""
    out = bytearray(); pos, n = 0, len(data)
    while True:
        obj = make_obj(); fed = 0
        try:
            while pos + fed < n and not obj.eof:
                chunk = data[pos + fed:pos + fed + 16384]
                fed += len(chunk)
                while True:
                    piece = obj.decompress(chunk, MAX_DECOMPRESSED + 1 - len(out))
                    out += piece
                    if len(out) > MAX_DECOMPRESSED: raise ValueError("decompressed envelope too large")
                    if obj.eof: break
                    chunk = obj.unconsumed_tail
                    if not chunk: break
        except ValueError:
            raise
        except Exception as e:  # zlib.error, EOFError, BadGzipFile (OSError), ...
            raise ValueError(f"bad {part} body: {e}") from e
        if not obj.eof: raise ValueError(f"truncated {part} body")
        consumed = fed - len(obj.unused_data)  # bytes belonging to this member
        pos += consumed
        if part != "gzip" or pos >= n: break
        if consumed == 0: raise ValueError(f"bad {part} body: empty member")
    return bytes(out)

def decode_body(data, encoding=""):
    """Decode a request body per Content-Encoding (gzip/deflate via
    stdlib; br via the optional brotli package). Raises ValueError on
    unsupported encodings, malformed/truncated bodies, or output
    beyond MAX_DECOMPRESSED (bounded streaming, never full allocation)."""
    enc = (encoding or "").lower().strip()
    if not enc or enc == "identity": return data
    for part in reversed([p.strip() for p in enc.split(",") if p.strip()]):
        if part == "gzip":
            data = _bounded_decompress(lambda: zlib.decompressobj(31), data, part)
        elif part == "deflate":
            data = _bounded_decompress(lambda: zlib.decompressobj(), data, part)
        elif part == "br":
            try: import brotli
            except ImportError: raise ValueError("unsupported Content-Encoding: br (brotli module unavailable)")
            obj = brotli.Decompressor(); out = bytearray()
            try:
                for i in range(0, len(data), 16384):
                    out += obj.process(data[i:i + 16384])
                    if len(out) > MAX_DECOMPRESSED: raise ValueError("decompressed envelope too large")
            except ValueError:
                raise
            except Exception as e:
                raise ValueError(f"bad br body: {e}") from e
            if hasattr(obj, "is_finished") and not obj.is_finished():
                raise ValueError("truncated br body")
            data = bytes(out)
        else: raise ValueError(f"unsupported Content-Encoding: {part}")
    return data

def parse_envelope(data):
    """Parse envelope bytes → (headers dict, [event dicts], skipped_items).
    Item payloads are length-prefixed per the envelope protocol; items
    that are not `event` are counted and skipped."""
    if isinstance(data, str): data = data.encode()
    lines = data.split(b"\n")
    if not lines: raise ValueError("empty envelope")
    headers = json.loads(lines[0].decode("utf-8", "replace"))
    pos = data.index(b"\n") + 1
    events, skipped = [], 0
    while pos < len(data):
        nl = data.find(b"\n", pos)
        if nl == -1: break
        try: item_head = json.loads(data[pos:nl].decode("utf-8", "replace"))
        except Exception: break
        pos = nl + 1
        if item_head.get("length") is None:
            # Length omitted: payload is the next newline-delimited line.
            end = data.find(b"\n", pos)
            if end == -1: payload, pos = data[pos:], len(data)
            else: payload, pos = data[pos:end], end + 1
            length = len(payload)
        else:
            length = int(item_head.get("length") or 0)
            payload = data[pos:pos + length]
            pos += length
            if data[pos:pos + 1] == b"\n": pos += 1
        if item_head.get("type") == "event":
            try: events.append(json.loads(payload.decode("utf-8", "replace")))
            except Exception: skipped += 1
        else:
            skipped += 1
    return headers, events, skipped

def _norm_value(v):
    return re.sub(r"\d+", "#", str(v or ""))[:200]

def _event_text(event):
    """Human text for events without exceptions: logentry-only events
    (e.g. from logging integrations) carry formatted/message there."""
    log = event.get("logentry") or {}
    if isinstance(log, dict):
        text = log.get("formatted") or log.get("message") or ""
        if text: return str(text)
    msg = event.get("message") or {}
    return str(msg.get("formatted") if isinstance(msg, dict) else msg)

def fingerprint(event, project_id=""):
    """Stable issue identity, scoped to the ingestion project so the
    same event sent to two projects never merges into one issue."""
    excs = ((event.get("exception") or {}).get("values") or [])
    if excs:
        last = excs[-1]
        frames = ((last.get("stacktrace") or {}).get("frames") or [])
        top = frames[-1] if frames else {}
        key = f"{project_id}|{last.get('type','')}|{_norm_value(last.get('value'))}|{top.get('filename','')}|{top.get('function','')}|{(top.get('lineno') or top.get('lineNo') or '')}"
    else:
        key = f"{project_id}|message|{_norm_value(_event_text(event))}"
    return hashlib.sha256(key.encode()).hexdigest()[:16]

def issue_title(event):
    excs = ((event.get("exception") or {}).get("values") or [])
    if excs:
        last = excs[-1]
        return f"{last.get('type', 'Error')}: {str(last.get('value', ''))[:160]}"
    return _event_text(event)[:160] or "Unknown error"

class Store:
    def __init__(self, db_path):
        self.path = str(db_path)
        self.con = sqlite3.connect(self.path, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript("""
        CREATE TABLE IF NOT EXISTS issues (
            fingerprint TEXT PRIMARY KEY, title TEXT, level TEXT, project_id TEXT,
            release TEXT, first_seen TEXT, last_seen TEXT, count INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT, event_id TEXT,
            ts TEXT, payload TEXT);
        """)
        self.con.commit()
        self._lock = threading.Lock()
    def close(self): self.con.close()
    def ingest(self, event, project_id=""):
        fp = fingerprint(event, str(project_id)); ts = event.get("timestamp") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with self._lock:
            cur = self.con.execute("SELECT count FROM issues WHERE fingerprint=?", (fp,))
            row = cur.fetchone()
            if row:
                self.con.execute("UPDATE issues SET count=count+1, last_seen=?, release=COALESCE(NULLIF(?,''), release), level=? WHERE fingerprint=?",
                                 (ts, event.get("release", ""), event.get("level", "error"), fp))
            else:
                self.con.execute("INSERT INTO issues VALUES (?,?,?,?,?,?,?,1)",
                                 (fp, issue_title(event), event.get("level", "error"), str(project_id),
                                  event.get("release", ""), ts, ts))
            self.con.execute("INSERT INTO events (fingerprint,event_id,ts,payload) VALUES (?,?,?,?)",
                             (fp, event.get("event_id", ""), ts, json.dumps(event)))
            self.con.commit()
        return fp
    def list_issues(self):
        return [dict(r) for r in self.con.execute("SELECT * FROM issues ORDER BY last_seen DESC")]
    def issue(self, fp):
        r = self.con.execute("SELECT * FROM issues WHERE fingerprint=?", (fp,)).fetchone()
        return dict(r) if r else None
    def latest_event(self, fp):
        r = self.con.execute("SELECT payload FROM events WHERE fingerprint=? ORDER BY id DESC LIMIT 1", (fp,)).fetchone()
        return json.loads(r["payload"]) if r else None
    def prune(self, days, now=None):
        cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((now or time.time()) - days * 86400))
        with self._lock:
            n = self.con.execute("DELETE FROM events WHERE ts < ?", (cutoff,)).rowcount
            self.con.commit()
        return n

def agent_packet(store, fp):
    issue = store.issue(fp)
    if not issue: raise KeyError(f"unknown fingerprint: {fp}")
    ev = store.latest_event(fp) or {}
    lines = [f"# {issue['title']}", "",
             f"- Fingerprint: {fp}", f"- Level: {issue['level']}", f"- Occurrences: {issue['count']}",
             f"- First seen: {issue['first_seen']}", f"- Last seen: {issue['last_seen']}"]
    if issue.get("release"): lines.append(f"- Release: {issue['release']}")
    if issue.get("project_id"): lines.append(f"- Project: {issue['project_id']}")
    excs = ((ev.get("exception") or {}).get("values") or [])
    if excs:
        lines += ["", "## Exception chain", ""]
        for ex in excs:
            lines.append(f"### {ex.get('type','')}: {ex.get('value','')}")
            frames = ((ex.get("stacktrace") or {}).get("frames") or [])
            for fr in frames[-8:]:
                loc = f"{fr.get('filename','?')}:{(fr.get('lineno') or fr.get('lineNo') or '?')}"
                lines.append(f"- `{loc}` in `{fr.get('function','?')}`")
    crumbs = ev.get("breadcrumbs") or {}
    crumbs = crumbs.get("values", []) if isinstance(crumbs, dict) else crumbs
    if crumbs:
        lines += ["", "## Breadcrumbs (latest first)", ""]
        for c in reversed(crumbs[-10:]):
            lines.append(f"- {c.get('timestamp','')} [{c.get('category','')}] {str(c.get('message',''))[:200]}")
    top = None
    if excs:
        frames = ((excs[-1].get("stacktrace") or {}).get("frames") or [])
        top = frames[-1] if frames else None
    lines += ["", "## Suggested first step", ""]
    if top:
        lines.append(f"Reproduce the path through `{top.get('function','?')}` in `{top.get('filename','?')}` (line {(top.get('lineno') or top.get('lineNo') or '?')}), trigger `{issue['title']}`, then fix and verify in the same environment that produced this event.")
    else:
        lines.append("No stack frames were captured; add local reproduction context (route, input, environment) before fixing.")
    lines.append("")
    return "\n".join(lines)

def make_server(store, host="127.0.0.1", port=9000):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _reply(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_POST(self):
            path = urlparse(self.path).path
            m = re.match(r"^/api/([^/]+)/envelope/?$", path) or re.match(r"^/envelope/?$", path)
            if not m: return self._reply(404, {"error": "not an envelope endpoint"})
            length = int(self.headers.get("Content-Length", 0) or 0)
            if length > MAX_BODY: return self._reply(413, {"error": "envelope too large"})
            body = self.rfile.read(length) if length else b""
            try:
                body = decode_body(body, self.headers.get("Content-Encoding", ""))
            except ValueError as e:
                code = 413 if "too large" in str(e) else 400
                return self._reply(code, {"error": str(e)})
            try:
                _headers, events, _skipped = parse_envelope(body)
            except Exception as e:
                return self._reply(400, {"error": f"bad envelope: {e}"})
            project = m.group(1) if m.lastindex else ""
            ids = []
            for ev in events:
                store.ingest(ev, project_id=project); ids.append(ev.get("event_id", ""))
            self._reply(200, {"id": ids[0] if ids else ""})
        def do_GET(self):
            if urlparse(self.path).path in ("/healthz", "/"):
                return self._reply(200, {"ok": True, "issues": len(store.list_issues())})
            return self._reply(404, {"error": "not found"})
    return ThreadingHTTPServer((host, port), Handler)

def main(argv=None):
    ap = argparse.ArgumentParser(prog="indieerrors", description="Flat self-hosted error tracking with agent issue packets.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_s = sub.add_parser("serve"); p_s.add_argument("--db", default="indieerrors.db"); p_s.add_argument("--host", default="127.0.0.1"); p_s.add_argument("--port", type=int, default=9000)
    p_i = sub.add_parser("ingest-envelope"); p_i.add_argument("file"); p_i.add_argument("--db", default="indieerrors.db")
    p_l = sub.add_parser("list"); p_l.add_argument("--db", default="indieerrors.db")
    p_p = sub.add_parser("packet"); p_p.add_argument("fingerprint"); p_p.add_argument("--db", default="indieerrors.db")
    args = ap.parse_args(argv)
    if args.cmd == "ingest-envelope":
        _h, events, skipped = parse_envelope(_Path(args.file).read_bytes())
        store = Store(args.db)
        fps = [store.ingest(ev) for ev in events]; store.close()
        print(json.dumps({"ingested": len(events), "skipped_items": skipped, "fingerprints": fps})); return 0
    if args.cmd == "serve":
        store = Store(args.db); srv = make_server(store, args.host, args.port)
        print(json.dumps({"listening": f"http://{args.host}:{srv.server_address[1]}", "db": args.db}))
        try: srv.serve_forever()
        except KeyboardInterrupt: pass
        return 0
    store = Store(args.db)
    if args.cmd == "list":
        print(json.dumps(store.list_issues(), indent=1)); return 0
    if args.cmd == "packet":
        print(agent_packet(store, args.fingerprint)); return 0
    return 0

if __name__ == "__main__": raise SystemExit(main())
