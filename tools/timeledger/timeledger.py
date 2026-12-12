"""TimeLedger: local-first dev-time ledger that credits agent work.

Three event sources, one local JSONL store you own:
- editor heartbeats: any editor plugin can call
  `timeledger heartbeat --project P --client C --file F`; consecutive
  heartbeats for a project count elapsed time between them, capped
  per gap so lunch does not become billable.
- manual entries: `timeledger log --project P --minutes 45` for work
  no tool saw.
- agent sessions: timestamps from local Claude Code/Codex logs are
  coalesced into active minutes per project (gaps capped), crediting
  the prompting/reviewing/waiting time keystroke counters miss.

Reports group minutes by project and client with CSV export for
invoicing. Full history stays local; there is no account and no
7-day-history upsell. Stdlib only.
"""
import argparse, csv, json, os, time
from pathlib import Path as _Path

DEFAULT_STORE = _Path.home() / ".local" / "share" / "timeledger" / "events.jsonl"
HEARTBEAT_GAP_CAP_MIN = 15
AGENT_GAP_CAP_MIN = 2

def _now_iso(epoch=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch or time.time()))

def _epoch(ts):
    try: return time.mktime(time.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    except Exception: return None

def append_event(store, event):
    p = _Path(store); p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as fh: fh.write(json.dumps(event) + "\n")
    return event

def heartbeat(store, project, client="", file="", source="editor", at=None):
    return append_event(store, {"kind": "heartbeat", "ts": at or _now_iso(), "project": project,
                                "client": client, "file": file, "source": source})

def log_minutes(store, project, minutes, client="", note="", at=None):
    return append_event(store, {"kind": "manual", "ts": at or _now_iso(), "project": project,
                                "client": client, "minutes": float(minutes), "note": note})

def load_events(store):
    p = _Path(store)
    if not p.exists(): return []
    out = []
    for line in p.read_text(errors="ignore").splitlines():
        try: out.append(json.loads(line))
        except Exception: continue
    return out

def _coalesce(points, cap_min):
    """Minutes from sorted epoch points: sum of gaps, each capped."""
    pts = sorted(points); total = 0.0
    for a, b in zip(pts, pts[1:]):
        total += min((b - a) / 60.0, cap_min)
    return total

def derive_minutes(events):
    """Turn stored events into minute rows: [{project, client, source, minutes}]."""
    rows = []
    beats = {}
    for e in events:
        if e.get("kind") == "manual":
            rows.append({"project": e["project"], "client": e.get("client", ""), "source": e.get("source", "manual"), "minutes": float(e.get("minutes", 0))})
        elif e.get("kind") == "heartbeat":
            t = _epoch(e.get("ts", ""))
            if t is not None: beats.setdefault(e["project"], {"client": e.get("client", ""), "source": e.get("source", "editor"), "pts": []})["pts"].append(t)
    for proj, info in beats.items():
        mins = _coalesce(info["pts"], HEARTBEAT_GAP_CAP_MIN)
        if mins > 0: rows.append({"project": proj, "client": info["client"], "source": info["source"], "minutes": round(mins, 2)})
    return rows

def agent_minutes_from_sessions(claude_dir=None, codex_dir=None):
    """[(project, minutes)] from local agent log timestamps, gaps capped."""
    per_project = {}
    def add(ts_list, project):
        pts = [t for t in (_epoch(x) for x in ts_list) if t is not None]
        if pts: per_project.setdefault(project, []).extend(pts)
    if claude_dir and _Path(claude_dir).exists():
        for f in sorted(_Path(claude_dir).rglob("*.jsonl")):
            stamps, cwd = [], None
            for line in f.read_text(errors="ignore").splitlines():
                try: o = json.loads(line)
                except Exception: continue
                if o.get("timestamp"): stamps.append(o["timestamp"])
                if o.get("cwd"): cwd = o["cwd"]
            add(stamps, os.path.basename(str(cwd).rstrip("/")) if cwd else "unknown")
    if codex_dir and _Path(codex_dir).exists():
        for f in sorted(_Path(codex_dir).rglob("*.jsonl")):
            stamps, cwd = [], None
            for line in f.read_text(errors="ignore").splitlines():
                try: o = json.loads(line)
                except Exception: continue
                if o.get("timestamp"): stamps.append(o["timestamp"])
                p = o.get("payload") or {}
                if o.get("type") == "session_meta" and p.get("cwd"): cwd = p["cwd"]
            add(stamps, os.path.basename(str(cwd).rstrip("/")) if cwd else "unknown")
    return [(proj, round(_coalesce(pts, AGENT_GAP_CAP_MIN), 2)) for proj, pts in sorted(per_project.items()) if _coalesce(pts, AGENT_GAP_CAP_MIN) > 0]

def ingest_agents(store, claude_dir=None, codex_dir=None, at=None):
    rows = []
    for proj, mins in agent_minutes_from_sessions(claude_dir, codex_dir):
        rows.append(append_event(store, {"kind": "manual", "ts": at or _now_iso(), "project": proj,
                                         "client": "", "minutes": mins, "note": "agent sessions (derived)", "source": "agent"}))
    return rows

def report(events, extra_rows=None):
    """Sum minutes by (project, client); source breakdown kept per row."""
    agg = {}
    for r in list(derive_minutes(events)) + list(extra_rows or []):
        key = (r["project"], r.get("client", ""))
        a = agg.setdefault(key, {"project": r["project"], "client": r.get("client", ""), "total_minutes": 0.0, "by_source": {}})
        a["total_minutes"] += float(r["minutes"])
        a["by_source"][r.get("source", "manual")] = a["by_source"].get(r.get("source", "manual"), 0.0) + float(r["minutes"])
    rows = sorted(agg.values(), key=lambda x: -x["total_minutes"])
    for r in rows: r["total_minutes"] = round(r["total_minutes"], 2)
    return rows

def write_csv(rows, path):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["project", "client", "total_minutes", "editor_minutes", "agent_minutes", "manual_minutes"])
        for r in rows:
            bs = r.get("by_source", {})
            w.writerow([r["project"], r["client"], r["total_minutes"], round(bs.get("editor", 0), 2), round(bs.get("agent", 0), 2), round(bs.get("manual", 0), 2)])
    return str(path)

def main(argv=None):
    ap = argparse.ArgumentParser(prog="timeledger", description="Local-first dev-time ledger crediting agent work.")
    ap.add_argument("--store", default=str(DEFAULT_STORE))
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_h = sub.add_parser("heartbeat"); p_h.add_argument("--project", required=True); p_h.add_argument("--client", default=""); p_h.add_argument("--file", default="")
    p_l = sub.add_parser("log"); p_l.add_argument("--project", required=True); p_l.add_argument("--minutes", type=float, required=True); p_l.add_argument("--client", default=""); p_l.add_argument("--note", default="")
    p_i = sub.add_parser("ingest-agents"); p_i.add_argument("--claude-dir", default=str(_Path.home() / ".claude" / "projects")); p_i.add_argument("--codex-dir", default=str(_Path.home() / ".codex" / "sessions"))
    p_r = sub.add_parser("report"); p_r.add_argument("--csv")
    args = ap.parse_args(argv)
    if args.cmd == "heartbeat":
        print(json.dumps(heartbeat(args.store, args.project, args.client, args.file))); return 0
    if args.cmd == "log":
        print(json.dumps(log_minutes(args.store, args.project, args.minutes, args.client, args.note))); return 0
    if args.cmd == "ingest-agents":
        rows = ingest_agents(args.store, args.claude_dir, args.codex_dir)
        print(json.dumps({"ingested": [{"project": r["project"], "minutes": r["minutes"]} for r in rows]})); return 0
    rows = report(load_events(args.store))
    if args.csv: write_csv(rows, args.csv)
    print(json.dumps({"rows": rows, "csv": args.csv}, indent=1)); return 0

if __name__ == "__main__": raise SystemExit(main())
