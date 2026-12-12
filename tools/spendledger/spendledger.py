"""SpendLedger: cross-harness agent spend accounting with budgets.

Reads local Claude Code session logs (~/.claude/projects/**/*.jsonl)
and Codex session logs (~/.codex/sessions/**/*.jsonl), normalises
token usage into events {ts, harness, project, model, input, output,
cache_read, cache_write}, and aggregates by project/day/model.

Costs are ESTIMATES from a built-in price table (USD per 1M tokens;
verify against current vendor pricing — tables are data, override
them). Unknown models contribute tokens but no cost, and are counted
separately so estimates never silently pretend completeness. Budgets
are monthly USD per project; evaluation reports ok / warn (>=80%) /
over (>=100%) against estimated spend.

Local files only; stdlib only. Parsers tolerate malformed lines by
skipping them — a ledger that crashes on one bad log line is useless.
"""
import argparse, json, os, time
from pathlib import Path as _Path

# USD per 1M tokens: input, output, cache_read, cache_write. Verify
# against current vendor pricing before relying on estimates.
DEFAULT_PRICES = [
    ("claude-opus",    {"input": 15.0, "output": 75.0, "cache_read": 1.5, "cache_write": 18.75}),
    ("claude-sonnet",  {"input": 3.0,  "output": 15.0, "cache_read": 0.3, "cache_write": 3.75}),
    ("claude-haiku",   {"input": 1.0,  "output": 5.0,  "cache_read": 0.1, "cache_write": 1.25}),
]

def price_for(model, prices=DEFAULT_PRICES):
    m = (model or "").lower()
    for prefix, table in prices:
        if m.startswith(prefix): return table
    return None

def estimate_cost(event, prices=DEFAULT_PRICES):
    p = price_for(event.get("model"), prices)
    if not p: return None
    return (event.get("input", 0) * p["input"] + event.get("output", 0) * p["output"]
            + event.get("cache_read", 0) * p["cache_read"] + event.get("cache_write", 0) * p["cache_write"]) / 1_000_000

def _project(cwd):
    return os.path.basename(str(cwd).rstrip("/")) if cwd else "unknown"

def parse_claude_file(path):
    events = []
    for line in _Path(path).read_text(errors="ignore").splitlines():
        try: o = json.loads(line)
        except Exception: continue
        msg = o.get("message") or {}
        u = msg.get("usage")
        if not isinstance(u, dict): continue
        events.append({"ts": o.get("timestamp"), "harness": "claude",
                       "project": _project(o.get("cwd")), "model": msg.get("model") or "unknown",
                       "input": u.get("input_tokens", 0) or 0, "output": u.get("output_tokens", 0) or 0,
                       "cache_read": u.get("cache_read_input_tokens", 0) or 0,
                       "cache_write": u.get("cache_creation_input_tokens", 0) or 0})
    return events

def parse_codex_file(path):
    events = []
    cwd = None
    for line in _Path(path).read_text(errors="ignore").splitlines():
        try: o = json.loads(line)
        except Exception: continue
        payload = o.get("payload") or {}
        if o.get("type") == "session_meta":
            cwd = payload.get("cwd") or cwd
            continue
        if o.get("type") != "token_usage_record": continue
        u = payload.get("usage")  # per-turn usage; thread totals would double-count
        if not isinstance(u, dict): continue
        events.append({"ts": o.get("timestamp"), "harness": "codex",
                       "project": _project(cwd or o.get("cwd")), "model": payload.get("model") or "unknown",
                       "input": u.get("input_tokens", 0) or 0, "output": u.get("output_tokens", 0) or 0,
                       "cache_read": u.get("cached_input_tokens", 0) or 0,
                       "cache_write": u.get("cache_write_input_tokens", 0) or 0})
    return events

def collect(claude_dir=None, codex_dir=None):
    events = []
    if claude_dir:
        for f in sorted(_Path(claude_dir).rglob("*.jsonl")): events.extend(parse_claude_file(f))
    if codex_dir:
        for f in sorted(_Path(codex_dir).rglob("*.jsonl")): events.extend(parse_codex_file(f))
    return events

def _in_window(ts, days, now=None):
    if days is None: return True
    if not ts: return False
    try:
        return ts >= time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((now or time.time()) - days * 86400))
    except Exception:
        return ts[:10] >= time.strftime("%Y-%m-%d", time.gmtime((now or time.time()) - days * 86400))

def aggregate(events, days=30, prices=DEFAULT_PRICES, now=None):
    """Totals by project (and overall): tokens, estimated cost, unknown-cost tokens."""
    by_project = {}
    unknown_events = 0
    for e in events:
        if not _in_window(e.get("ts"), days, now): continue
        agg = by_project.setdefault(e["project"], {"project": e["project"], "events": 0, "input": 0, "output": 0,
                                                    "cache_read": 0, "cache_write": 0, "est_cost_usd": 0.0, "unknown_cost_events": 0})
        agg["events"] += 1
        for k in ("input", "output", "cache_read", "cache_write"): agg[k] += e.get(k, 0) or 0
        c = estimate_cost(e, prices)
        if c is None:
            agg["unknown_cost_events"] += 1; unknown_events += 1
        else:
            agg["est_cost_usd"] += c
    rows = sorted(by_project.values(), key=lambda r: -r["est_cost_usd"])
    return {"days": days, "projects": rows,
            "total_est_cost_usd": round(sum(r["est_cost_usd"] for r in rows), 4),
            "unknown_cost_events": unknown_events,
            "note": "Costs are estimates from the price table; unknown-cost events are excluded from est_cost_usd."}

def evaluate_budgets(report, budgets):
    """budgets: {project: monthly_usd}. Returns per-project status rows."""
    rows = []
    for proj, budget in sorted((budgets or {}).items()):
        spend = next((r["est_cost_usd"] for r in report["projects"] if r["project"] == proj), 0.0)
        ratio = (spend / budget) if budget else 0.0
        status = "over" if ratio >= 1.0 else ("warn" if ratio >= 0.8 else "ok")
        rows.append({"project": proj, "budget_usd": budget, "est_spend_usd": round(spend, 4),
                     "ratio": round(ratio, 4), "status": status})
    return rows

def load_budgets(path):
    p = _Path(path)
    return json.loads(p.read_text()) if p.exists() else {}

def save_budget(path, project, usd):
    b = load_budgets(path); b[project] = float(usd)
    _Path(path).write_text(json.dumps(b, indent=1, sort_keys=True))
    return b

def main(argv=None):
    ap = argparse.ArgumentParser(prog="spendledger", description="Cross-harness agent spend accounting with budgets (estimates).")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--claude-dir", default=None)
    common.add_argument("--codex-dir", default=None)
    common.add_argument("--days", type=int, default=None)
    for a in (ap,): a.add_argument("--claude-dir", default=None, dest="top_claude_dir"); a.add_argument("--codex-dir", default=None, dest="top_codex_dir"); a.add_argument("--days", type=int, default=None, dest="top_days")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("report", parents=[common])
    p_b = sub.add_parser("budget", parents=[common]); p_b.add_argument("project"); p_b.add_argument("usd"); p_b.add_argument("--file", default="spendledger-budgets.json")
    p_a = sub.add_parser("alerts", parents=[common]); p_a.add_argument("--file", default="spendledger-budgets.json")
    args = ap.parse_args(argv)
    if args.cmd == "budget":
        print(json.dumps({"budgets": save_budget(args.file, args.project, args.usd)})); return 0
    claude_dir = args.claude_dir or args.top_claude_dir or str(_Path.home() / ".claude" / "projects")
    codex_dir = args.codex_dir or args.top_codex_dir or str(_Path.home() / ".codex" / "sessions")
    days = args.days if args.days is not None else (args.top_days if args.top_days is not None else 30)
    events = collect(claude_dir if _Path(claude_dir).exists() else None,
                     codex_dir if _Path(codex_dir).exists() else None)
    report = aggregate(events, days=days)
    if args.cmd == "alerts":
        rows = evaluate_budgets(report, load_budgets(args.file))
        print(json.dumps({"budgets": rows, "alert": any(r["status"] == "over" for r in rows)}, indent=1))
        return 1 if any(r["status"] == "over" for r in rows) else 0
    print(json.dumps(report, indent=1)); return 0

if __name__ == "__main__": raise SystemExit(main())
