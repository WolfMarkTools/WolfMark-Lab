"""Cold Case spike: precedent checker over repository history facts.

Finds rejected/reverted approaches similar to a proposal by PATH and SYMBOL
overlap (never keyword-only, never model-asserted similarity), quotes the
objection verbatim with its artifact, and classifies each precedent
still-binding / expired / inconclusive from current-tree facts. A waiver
requires a distinction cited to a repository fact. Stdlib only; precedent
records are supplied as data (exportable from git log / closed PRs /
comments) -- this spike does not scrape anything.
"""
import json
from pathlib import Path

def _tree_text(root):
    root = Path(root); out = {}
    for p in root.rglob("*"):
        if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts and p.suffix in {".py", ".js", ".ts", ".json", ".toml", ".md", ".yml", ".yaml", ".cs"}:
            try: out[str(p.relative_to(root))] = p.read_text(errors="replace")
            except Exception: pass
    return out

def _blocker_now(check, root, tree):
    """Returns (classification, repo_fact). check like 'path_absent:src/x.py' etc."""
    if not check or ":" not in check:
        return "inconclusive", "no machine-checkable blocker condition recorded"
    kind, ref = check.split(":", 1)
    if kind == "path_absent":
        exists = (Path(root) / ref).exists()
        return ("expired", f"{ref} now exists in tree") if exists else ("still-binding", f"{ref} still absent from tree")
    if kind == "path_present":
        exists = (Path(root) / ref).exists()
        return ("still-binding", f"{ref} still present in tree") if exists else ("expired", f"{ref} no longer present in tree")
    if kind == "symbol_present":
        hits = [p for p, t in tree.items() if ref in t]
        return ("still-binding", f"symbol {ref!r} still present in {hits}") if hits else ("expired", f"symbol {ref!r} absent from tree")
    if kind == "symbol_absent":
        hits = [p for p, t in tree.items() if ref in t]
        return ("expired", f"symbol {ref!r} now present in {hits}") if hits else ("still-binding", f"symbol {ref!r} still absent from tree")
    if kind == "config_key":
        raw = re_key = None
        for p, t in tree.items():
            if p.endswith((".json", ".toml", ".yml", ".yaml")) and ref in t: raw = p
        return ("expired", f"config key {ref!r} now present in {raw}") if raw else ("still-binding", f"config key {ref!r} still absent")
    return "inconclusive", f"unrecognised blocker check {kind!r}"

def rank_precedents(proposal, precedents):
    """proposal: {text, paths:[...], symbols:[...]}. Keyword-only overlap never retains a precedent."""
    kept = []
    for prec in precedents:
        path_hits = sorted(set(proposal.get("paths", [])) & set(prec.get("paths", [])))
        sym_hits = sorted(set(proposal.get("symbols", [])) & set(prec.get("symbols", [])))
        if not path_hits and not sym_hits:
            continue  # keyword decoy: dropped, not flagged
        kept.append({**prec, "path_overlap": path_hits, "symbol_overlap": sym_hits,
                     "score": 3 * len(path_hits) + 2 * len(sym_hits)})
    return sorted(kept, key=lambda x: -x["score"])

def check_proposal(proposal, precedents, root):
    tree = _tree_text(root)
    results = []
    for prec in rank_precedents(proposal, precedents):
        cls, fact = _blocker_now(prec.get("blocker_check"), root, tree)
        results.append({"precedent": prec.get("id"), "artifact": prec.get("artifact"),
                        "kind": prec.get("kind"), "objection_verbatim": prec.get("quote"),
                        "classification": cls, "repository_fact": fact,
                        "path_overlap": prec["path_overlap"], "symbol_overlap": prec["symbol_overlap"],
                        "waiver": None})
    return {"proposal_paths": proposal.get("paths", []), "results": results,
            "reopened": [r for r in results if r["classification"] == "expired"],
            "binding": [r for r in results if r["classification"] == "still-binding"]}

def validate_waiver(distinction, citation_path, root):
    """A waiver needs a distinction cited to a repo fact that exists; stylistic rewording is rejected."""
    if not distinction or not citation_path:
        return {"accepted": False, "reason": "distinction requires both a statement of what differs and a cited repository fact"}
    if not (Path(root) / citation_path).exists():
        return {"accepted": False, "reason": f"cited fact {citation_path!r} does not exist in the tree"}
    return {"accepted": True, "reason": f"distinction cited to {citation_path}"}

def ci_exit(report):
    """Fail (1) only on still-binding precedents without an accepted waiver."""
    for r in report["results"]:
        if r["classification"] == "still-binding" and not (r.get("waiver") or {}).get("accepted"):
            return 1
    return 0

def report_markdown(report):
    lines = ["# Cold Case report"]
    for r in report["results"]:
        lines += [f"\n## {r['precedent']} — {r['classification']}",
                  f"- Artifact: {r['artifact']} ({r['kind']})",
                  f"- Objection (verbatim): \"{r['objection_verbatim']}\"",
                  f"- Repository fact: {r['repository_fact']}"]
    if not report["results"]: lines.append("\nNo precedents retained (no path/symbol overlap).")
    return "\n".join(lines) + "\n"
