"""PinWatch: pin installed skills/MCP servers; report silent capability drift.

An audit at install time goes stale the moment the skill updates or the
MCP server ships a new version. PinWatch snapshots what is actually
installed — file hashes plus a capability manifest (scripts, network
hosts, env vars requested, shell-execution patterns, MCP command/env)
— into a local lockfile. `check` recomputes the manifest and reports
changes in plain language; nothing is re-approved silently. `accept`
re-pins one item after a human has read the diff.

Skill targets are directories (a directory containing SKILL.md is
recognised as a skill; any directory works). MCP targets are JSON
config files with an `mcpServers` object, or a JSON descriptor with
`command`/`args`/`url`/`env`. Stdlib only; local files only.
"""
import argparse, hashlib, json, re, time
from pathlib import Path as _Path

_URL_RE = re.compile(r"https?://([A-Za-z0-9.-]+)")
_ENV_RE = re.compile(r"\$\{?([A-Z][A-Z0-9_]*)\}?|environ(?:\.get)?\(\s*[\"']([A-Z][A-Z0-9_]*)[\"']|process\.env\.([A-Z][A-Z0-9_]*)")
_EXEC_PATTERNS = {
    "shell-exec": re.compile(r"\b(subprocess|os\.system|os\.popen|Popen|spawn|execSync|execFile)\b"),
    "pipe-to-shell": re.compile(r"\|\s*(sh|bash|zsh)\b|\bcurl\b[^|]*\|\s*"),
    "download-exec": re.compile(r"\b(curl|wget)\b"),
    "sensitive-path": re.compile(r"(~/\.ssh|\.env\b|/etc/(passwd|shadow)|id_rsa|\.aws/credentials)"),
}
_SCRIPT_SUFFIXES = {".sh", ".bash", ".py", ".js", ".mjs", ".rb", ".pl", ".ps1", ".bat"}

def _sha(data): return hashlib.sha256(data).hexdigest()

def scan_skill_dir(path):
    root = _Path(path)
    if not root.is_dir(): raise NotADirectoryError(f"not a directory: {path}")
    files, urls, env_refs, patterns = {}, set(), set(), set()
    scripts = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts: continue
        rel = str(p.relative_to(root))
        if len(files) >= 500: break
        try: data = p.read_bytes()
        except OSError: continue
        files[rel] = {"sha256": _sha(data), "size": len(data)}
        if p.suffix.lower() in _SCRIPT_SUFFIXES: scripts.append(rel)
        if len(data) > 1_000_000: continue
        try: text = data.decode("utf-8", errors="strict")
        except (UnicodeDecodeError, ValueError): continue
        urls.update(_URL_RE.findall(text))
        for m in _ENV_RE.finditer(text):
            for g in m.groups():
                if g: env_refs.add(g)
        for name, pat in _EXEC_PATTERNS.items():
            if pat.search(text): patterns.add(name)
    return {"type": "skill", "path": str(root), "source": str(root.resolve()), "file_count": len(files), "files": files,
            "capabilities": {"scripts": sorted(scripts), "network_hosts": sorted(urls),
                             "env_refs": sorted(env_refs), "exec_patterns": sorted(patterns)}}

def _item_id(kind, name, source):
    """Item identity namespaced by source target, so same-basename
    skills (or same-name MCP servers in different configs) cannot
    collide and overwrite each other's pins."""
    digest = hashlib.sha256(str(_Path(source).resolve()).encode()).hexdigest()[:8]
    return f"{kind}:{name}@{digest}"

def scan_mcp_entry(name, spec, source=""):
    env = spec.get("env") or {}
    url = spec.get("url") or ""
    host = (_URL_RE.search(url).group(1) if _URL_RE.search(url) else None)
    return {"type": "mcp", "name": name, "source": str(_Path(source).resolve()) if source else "", "command": spec.get("command", ""),
            "args": [str(a) for a in spec.get("args") or []],
            "url_host": host, "env_keys": sorted(env.keys()) if isinstance(env, dict) else [],
            "capabilities": {"scripts": [], "network_hosts": [host] if host else [],
                             "env_refs": sorted(env.keys()) if isinstance(env, dict) else [],
                             "exec_patterns": []}}

def scan_target(path):
    """Return {item_id: manifest}. A directory → one skill item; a JSON
    file with mcpServers → one item per server; otherwise one generic item."""
    p = _Path(path)
    if p.is_dir():
        return {_item_id("skill", p.name, p): scan_skill_dir(p)}
    if p.is_file() and p.suffix.lower() == ".json":
        data = json.loads(p.read_text())
        if isinstance(data.get("mcpServers"), dict):
            return {_item_id("mcp", n, p): scan_mcp_entry(n, s if isinstance(s, dict) else {}, source=p) for n, s in data["mcpServers"].items()}
        if any(k in data for k in ("command", "url", "args")):
            name = data.get("name") or p.stem
            return {_item_id("mcp", name, p): scan_mcp_entry(name, data, source=p)}
    raise ValueError(f"unsupported pin target (need a directory or MCP JSON): {path}")

def load_lock(path):
    p = _Path(path)
    return json.loads(p.read_text()) if p.exists() else {"version": 1, "items": {}}

def save_lock(path, lock):
    _Path(path).write_text(json.dumps(lock, indent=1, sort_keys=True))
    return path

def pin(paths, lock_path, lock=None):
    lock = lock if lock is not None else load_lock(lock_path)
    added = []
    for path in paths:
        for item_id, manifest in scan_target(path).items():
            lock["items"][item_id] = {"pinned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "manifest": manifest}
            added.append(item_id)
    lock["version"] = 1
    save_lock(lock_path, lock)
    return added

def diff_manifests(old, new):
    """Plain-language change list between two manifests (either kind)."""
    changes = []
    if old.get("type") != new.get("type"):
        changes.append(f"type changed: {old.get('type')} → {new.get('type')}")
    oc, nc = old.get("capabilities", {}), new.get("capabilities", {})
    for key, label in (("scripts", "script"), ("network_hosts", "network host"), ("env_refs", "env var"), ("exec_patterns", "execution pattern")):
        for v in sorted(set(nc.get(key, [])) - set(oc.get(key, []))):
            changes.append(f"added {label}: {v}")
        for v in sorted(set(oc.get(key, [])) - set(nc.get(key, []))):
            changes.append(f"removed {label}: {v}")
    if old.get("type") == "mcp":
        if old.get("command") != new.get("command"):
            changes.append(f"command changed: {old.get('command')!r} → {new.get('command')!r}")
        if old.get("args") != new.get("args"):
            changes.append(f"args changed: {old.get('args')} → {new.get('args')}")
        if old.get("url_host") != new.get("url_host"):
            changes.append(f"endpoint host changed: {old.get('url_host')} → {new.get('url_host')}")
    of, nf = old.get("files", {}), new.get("files", {})
    for rel in sorted(set(nf) - set(of)): changes.append(f"added file: {rel}")
    for rel in sorted(set(of) - set(nf)): changes.append(f"removed file: {rel}")
    for rel in sorted(set(of) & set(nf)):
        if of[rel].get("sha256") != nf[rel].get("sha256"): changes.append(f"modified file: {rel}")
    return changes

def check(paths, lock_path):
    """Re-scan targets and diff against the lock. Returns {item_id: [changes]}.
    Pins belonging to a checked source but no longer present in it are
    reported as removed; pins from unchecked sources are left alone."""
    lock = load_lock(lock_path)
    results = {}
    seen, sources = set(), set()
    for path in paths:
        try: sources.add(str(_Path(path).resolve()))
        except Exception: sources.add(str(path))
        for item_id, manifest in scan_target(path).items():
            seen.add(item_id)
            pinned = lock["items"].get(item_id)
            if not pinned:
                results[item_id] = ["not pinned — run: pinwatch pin"]
            else:
                results[item_id] = diff_manifests(pinned["manifest"], manifest)
    for item_id, entry in lock["items"].items():
        if item_id in seen: continue
        src = (entry.get("manifest") or {}).get("source", "")
        try: src_key = str(_Path(src).resolve()) if src else ""
        except Exception: src_key = str(src)
        if src_key in sources:
            results[item_id] = ["removed since pin"]
    return results

def accept(item_id, path, lock_path, note=""):
    """Re-pin only the named item; unrelated pins in the same file stay."""
    items = scan_target(path)
    if item_id not in items: raise KeyError(f"{item_id} not found in {path}")
    lock = load_lock(lock_path)
    lock["items"][item_id] = {"pinned_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                              "manifest": items[item_id], "accept_note": note}
    save_lock(lock_path, lock)
    return item_id

def accept_removal(item_id, lock_path):
    """Acknowledge an intentional removal: delete its stale pin only.
    `accept` cannot do this (the item no longer exists to re-pin), and
    `pin` only adds/overwrites — without this, removed-server drift
    could never be cleared."""
    lock = load_lock(lock_path)
    if item_id not in lock["items"]: raise KeyError(f"{item_id} not found in lockfile")
    del lock["items"][item_id]
    save_lock(lock_path, lock)
    return item_id

def main(argv=None):
    ap = argparse.ArgumentParser(prog="pinwatch", description="Pin installed skills/MCP servers and detect silent capability drift.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("pin", "check"):
        p = sub.add_parser(name); p.add_argument("paths", nargs="+"); p.add_argument("--lock", default="pinwatch.lock.json")
    p = sub.add_parser("accept"); p.add_argument("item_id"); p.add_argument("path"); p.add_argument("--lock", default="pinwatch.lock.json"); p.add_argument("--note", default="")
    p_ar = sub.add_parser("accept-removal"); p_ar.add_argument("item_id"); p_ar.add_argument("--lock", default="pinwatch.lock.json")
    args = ap.parse_args(argv)
    if args.cmd == "pin":
        print(json.dumps({"pinned": pin(args.paths, args.lock)})); return 0
    if args.cmd == "check":
        res = check(args.paths, args.lock)
        drift = {k: v for k, v in res.items() if v}
        print(json.dumps({"ok": not drift, "drift": drift}, indent=1))
        return 0 if not drift else 1
    if args.cmd == "accept":
        print(json.dumps({"accepted": accept(args.item_id, args.path, args.lock, args.note)})); return 0
    if args.cmd == "accept-removal":
        print(json.dumps({"removal_accepted": accept_removal(args.item_id, args.lock)})); return 0
    return 0

if __name__ == "__main__": raise SystemExit(main())
