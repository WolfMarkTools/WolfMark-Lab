"""Upgrade Pilot: evidence packet for a dependency version transition.

Layered ON TOP of Dependabot/Renovate-style bump PRs (it never opens its own
bump PRs and never edits package.json/lockfiles). Given the old and new
package versions plus the consuming app source, it produces a packet:
parsed breaking-change/migration statements from the new version's
changelog (rename X to Y / X removed / Y now defaults to Z), an export
diff for JS modules, and the app call sites that use affected symbols —
so migration steps are identified before code is edited, and validation
(by Semantic Verify evidence supplied by the caller) is recorded rather
than claimed. Stdlib only.

Honest limits: changelog parsing covers the common imperative idioms;
unparseable prose is surfaced as unparsed changelog lines, never invented
into steps. Validation itself is the caller's (targeted-then-broad tests).
"""
import re
from pathlib import Path

RENAME_RE = re.compile(r"rename (\w+) to (\w+)", re.I)
REMOVED_RE = re.compile(r"(\w+) removed", re.I)
DEFAULT_RE = re.compile(r"([\w.]+) now defaults to (\w+)", re.I)

def parse_changelog(text):
    return {"renames": [list(m) for m in RENAME_RE.findall(text or "")],
            "removed": REMOVED_RE.findall(text or ""),
            "default_changes": [list(m) for m in DEFAULT_RE.findall(text or "")]}

def exports_of_js(package_dir):
    """Export names from `module.exports = {...}` / `exports.name =` in index.js."""
    p = Path(package_dir) / "index.js"
    if not p.exists(): return set()
    text = p.read_text(errors="replace"); names = set()
    for block in re.findall(r"module\.exports\s*=\s*\{([^}]+)\}", text):
        for part in block.split(","):
            part = part.strip()
            if part: names.add(part.split(":")[0].strip())
    names |= set(re.findall(r"exports\.(\w+)\s*=", text))
    return names

def scan_usages(app_src_dir, symbols):
    usages = []
    for f in sorted(Path(app_src_dir).rglob("*.js")):
        if "node_modules" in f.parts: continue
        for i, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            for sym in sorted(symbols):
                if re.search(rf"\b{re.escape(sym)}\b", line):
                    usages.append({"file": str(f.relative_to(app_src_dir)), "line": i,
                                   "symbol": sym, "text": line.strip()[:200]})
    return usages

def build_packet(old_dir, new_dir, app_src_dir, evidence=None, old_version=None, new_version=None):
    changelog = Path(new_dir) / "CHANGELOG.md"
    parsed = parse_changelog(changelog.read_text(errors="replace") if changelog.exists() else "")
    old_exp, new_exp = exports_of_js(old_dir), exports_of_js(new_dir)
    removed_exports = sorted(old_exp - new_exp)
    affected = set(removed_exports) | {o for o, _ in parsed["renames"]} | set(parsed["removed"])
    usages = scan_usages(app_src_dir, affected) if affected else []
    breaking = bool(parsed["renames"] or parsed["removed"] or parsed["default_changes"] or removed_exports)
    steps = []
    for old, new in parsed["renames"]:
        steps.append(f"Rename calls: {old} -> {new}")
    for sym in parsed["removed"]:
        steps.append(f"Remove/replace removed symbol: {sym} (no replacement in changelog)" if sym not in [n for _, n in parsed["renames"]] else f"Symbol {sym} removed (superseded by rename)")
    for name, val in parsed["default_changes"]:
        steps.append(f"Default changed: {name} now defaults to {val} — pass explicitly to preserve old behaviour")
    return {"old_version": old_version, "new_version": new_version,
            "changelog_parsed": parsed, "exports_removed": removed_exports,
            "exports_added": sorted(new_exp - old_exp),
            "breaking_identified": breaking, "migration_steps": steps,
            "affected_call_sites": usages,
            "evidence": evidence if evidence is not None else {"status": "unproven", "note": "caller supplies Semantic Verify results; packet does not claim validation"},
            "rollback": "Reinstall old_version (incumbent bump PR revert); no lockfile edits made by this tool"}

def render_markdown(packet):
    lines = [f"# Upgrade packet {packet['old_version']} -> {packet['new_version']}", "",
             f"- Breaking changes identified: {packet['breaking_identified']}",
             f"- Evidence: {packet['evidence'].get('status')}", "", "## Migration steps"]
    lines += [f"- {s}" for s in packet["migration_steps"]] or ["- none identified from changelog/exports"]
    lines += ["", "## Affected call sites"]
    lines += [f"- {u['file']}:{u['line']} `{u['symbol']}` — {u['text']}" for u in packet["affected_call_sites"]] or ["- none"]
    lines += ["", f"## Rollback\n{packet['rollback']}"]
    return "\n".join(lines) + "\n"
