"""RepoMap: selective, task-oriented repository map (Rules Forge mode).

Generates a compact map of a repository for agent/human onboarding:
entry points, build/test commands and locations, operational scripts,
skills, licence, and generated/do-not-touch areas — each line carrying the
reason it was selected. Deliberately NOT a tree dump: on a 544-file repo the
map is ~60 tokens vs ~5,800 for a full listing (round-2 benchmark).

Rules Forge boundary: this module produces task context only. Rule
resolution, precedence and instruction policy stay in Rules Forge; token
budgeting of the surrounding session stays with Context Budget.

Stdlib only. Size gate (from benchmarking): below ~15 files a plain
listing is cheaper — callers should skip the map there.
"""
import argparse, json, re, sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules"}

def tokens(text):
    return max(1, (len(text) + 3) // 4)

def listing(root):
    root = Path(root); out = []
    for p in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in p.parts): continue
        if p.is_file(): out.append(str(p.relative_to(root)))
    return out

def _read(root, rel, limit=None):
    p = Path(root) / rel
    if not p.exists() or not p.is_file(): return None
    t = p.read_text(errors="replace")
    return t[:limit] if limit else t

def selective_map(root):
    root = Path(root); files = listing(root)
    lines = [f"# selective map: {root.name} ({len(files)} files)"]; reasons = []
    def add(line, why): lines.append(line); reasons.append(why)
    pkg = _read(root, "package.json")
    if pkg:
        try:
            data = json.loads(pkg); scripts = data.get("scripts", {})
            if scripts: add(f"package scripts: {json.dumps(scripts)}", "build/test commands from package.json")
            if data.get("main"): add(f"entry (package main): {data['main']}", "declared entry point")
        except Exception: pass
    if _read(root, "pyproject.toml"):
        add("python project: pyproject.toml present (declarative build-system)", "manifest")
        for cand in ("src/app/main.py", "src/main.py", "main.py", "__main__.py"):
            if (root / cand).exists(): add(f"entry: {cand}", "conventional python entry")
    if (root / "plugin.yaml").exists(): add("entry/plugin manifest: plugin.yaml", "declared plugin entry")
    pj = [f for f in files if f.endswith("plugin.json")]
    if pj: add(f"entry/plugin manifest: {pj[0]}", "declared plugin entry")
    for f in files:
        if re.search(r"(^|/)tests?/", f) and f.endswith((".py", ".mjs", ".js")):
            add(f"tests: {f}", "test location"); break
    gen = [f for f in files if re.search(r"generated|__pycache__|(^|/)dist/", f)]
    checked = 0
    for f in files:
        if checked >= 200: break
        if f.endswith((".py", ".js", ".ts", ".mjs")):
            head = _read(root, f, 200) or ""; checked += 1
            if "GENERATED" in head and "DO NOT EDIT" in head and f not in gen: gen.append(f)
    if gen: add(f"generated/do-not-touch: {gen[0]} (+{len(gen)-1} more)", "generated marker/path")
    sk = [f for f in files if f.endswith("SKILL.md")]
    if sk: add(f"skills: {sk[0]} (+{len(sk)-1} more)", "agent skill entry points")
    scripts = [f for f in files if (f.startswith("scripts/") or "/scripts/" in f) and f.endswith((".mjs", ".js", ".sh", ".py"))]
    if scripts: add(f"operational scripts: {scripts[0]} (+{len(scripts)-1} more)", "scripts directory")
    if (root / "LICENSE").exists(): add("licence: LICENSE", "root licence file")
    if (root / "Makefile").exists():
        targets = re.findall(r"^([a-zA-Z][\w-]*):", _read(root, "Makefile") or "", re.M)
        if targets: add(f"make targets: {', '.join(sorted(set(targets)))}", "Makefile targets")
    generation_opens = checked + sum(1 for n in ("package.json", "pyproject.toml", "Makefile") if (root / n).exists())
    text = "\n".join(lines)
    return {"root": str(root), "repo_files": len(files), "text": text, "lines": lines,
            "reasons": reasons, "est_tokens": tokens(text),
            "generation_file_opens": generation_opens,
            "small_repo_note": "fewer than ~15 files: a plain listing is cheaper than this map" if len(files) < 15 else None}

def main(argv=None):
    ap = argparse.ArgumentParser(description="Print a selective repository map")
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    m = selective_map(args.path)
    if args.json:
        print(json.dumps(m, indent=1))
    else:
        print(m["text"])
        if m["small_repo_note"]: print(f"# note: {m['small_repo_note']}", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
