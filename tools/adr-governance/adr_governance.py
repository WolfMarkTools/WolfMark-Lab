"""ADR Governance spike (Rules Forge extension prototype, NOT a product).

Discovers ADR markdown with simple frontmatter (title/status/paths/forbidden),
selects only ADRs applicable to a changed file set, surfaces conflicts with
provenance, and can draft a NEW ADR proposal without rewriting existing ones.
Stdlib only.
"""
import fnmatch, re
from pathlib import Path

def _frontmatter(text):
    meta = {}
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            for line in text[3:end].splitlines():
                if ":" not in line: continue
                k, v = line.split(":", 1); k, v = k.strip(), v.strip()
                if v.startswith("[") and v.endswith("]"):
                    meta[k] = [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
                else:
                    meta[k] = v.strip("\"'")
    return meta

def load_adrs(root, adr_dirs=("docs/adr", "docs/decisions", "adr")):
    root = Path(root); out = []
    for d in adr_dirs:
        base = root / d
        if not base.exists(): continue
        for p in sorted(base.rglob("*.md")):
            text = p.read_text(errors="replace")
            meta = _frontmatter(text)
            title = meta.get("title") or (text.splitlines()[0].lstrip("# ").strip() if text.splitlines() else p.name)
            out.append({"path": str(p.relative_to(root)), "title": title,
                        "status": (meta.get("status") or "unknown").lower(),
                        "paths": meta.get("paths") or meta.get("scope") or [],
                        "forbidden": meta.get("forbidden") or []})
    return out

def applicable_adrs(changed_files, adrs, statuses=("accepted",)):
    selected, skipped = [], []
    for a in adrs:
        if a["status"] not in statuses:
            skipped.append({**a, "skip_reason": f"status {a['status']!r} not in {statuses}"}); continue
        pats = a["paths"] if isinstance(a["paths"], list) else [a["paths"]]
        hits = [f for f in changed_files if any(fnmatch.fnmatch(f, p) or f.startswith(p.rstrip("/") + "/") for p in pats)]
        if hits: selected.append({**a, "matched_files": hits})
    return {"selected": selected, "skipped": skipped,
            "unrelated_not_loaded": [a["path"] for a in adrs if a not in selected]}

def conflicts(snippets, adrs):
    """snippets: {path: text}. Forbidden pattern hits are reported with ADR provenance."""
    out = []
    sel = applicable_adrs(list(snippets), adrs)["selected"]
    by_path = {a["path"]: a for a in sel}
    for path, text in snippets.items():
        for a in sel:
            if path not in a["matched_files"]: continue
            for pat in (a["forbidden"] if isinstance(a["forbidden"], list) else [a["forbidden"]]):
                if pat and pat in text:
                    out.append({"file": path, "pattern": pat, "adr": a["path"], "adr_title": a["title"],
                                "evidence": f"forbidden pattern {pat!r} from {a['path']}"})
    return out

def draft_proposal(root, title, paths, context="", decision=""):
    root = Path(root)
    adr_dir = root / "docs" / "adr"; adr_dir.mkdir(parents=True, exist_ok=True)
    nums = [int(m.group(1)) for p in adr_dir.glob("[0-9]*.md") if (m := re.match(r"(\d+)-", p.name))]
    n = (max(nums) + 1) if nums else 1
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    p = adr_dir / f"{n:04d}-{slug}.md"
    paths_yaml = ", ".join(paths)
    p.write_text(f"---\ntitle: {title}\nstatus: proposed\npaths: [{paths_yaml}]\n---\n\n"
                 f"# {title}\n\n## Context\n\n{context}\n\n## Decision (proposed)\n\n{decision}\n\n"
                 "_Proposal only — existing ADRs are never rewritten by this tool._\n")
    return str(p.relative_to(root))
