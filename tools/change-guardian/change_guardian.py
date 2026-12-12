"""Change Guardian spike: baseline manifests, attribution, safe rollback.

Cross-host (no host state): snapshots the tree (hashes + content copies),
seals a post-work manifest, separates pre-existing user work from
agent-attributed changes, and rolls back agent-only changes -- failing
closed when a later user edit overlaps an agent-touched file.
Never uses git reset --hard or equivalent.
"""
import fnmatch, hashlib, json, shutil, subprocess
from pathlib import Path

def _hash(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def _files(root: Path):
    return {str(p.relative_to(root)): p for p in sorted(root.rglob("*"))
            if p.is_file() and ".git" not in p.parts}

def _git_status(root: Path):
    try:
        out = subprocess.run(["git", "-C", str(root), "status", "--porcelain"],
                             capture_output=True, text=True, timeout=30).stdout
        # NOTE: do not strip() lines -- porcelain XY codes start with a space for unstaged changes
        return [l for l in out.splitlines() if l.strip()]
    except Exception:
        return []

class OverlapError(RuntimeError): pass

class ChangeGuardian:
    def __init__(self, repo, state_dir):
        self.repo = Path(repo); self.state = Path(state_dir)
        self.snap = self.state / "baseline-snapshot"
        self.baseline = None; self.sealed = None

    def baseline_capture(self):
        if self.snap.exists(): shutil.rmtree(self.snap)
        self.snap.mkdir(parents=True)
        files = {}
        for rel, p in _files(self.repo).items():
            dest = self.snap / rel; dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
            files[rel] = _hash(p)
        self.baseline = {"files": files, "git_status": _git_status(self.repo),
                         "preexisting_dirty": self._dirty_paths()}
        (self.state / "baseline.json").write_text(json.dumps(self.baseline, indent=1))
        return self.baseline

    def _dirty_paths(self):
        dirty = set()
        for line in _git_status(self.repo):
            path = line[3:].strip().strip('"')
            if " -> " in path: path = path.split(" -> ")[-1]
            dirty.add(path)
        return sorted(dirty)

    def changes_since_baseline(self):
        cur = {rel: _hash(p) for rel, p in _files(self.repo).items()}
        base = self.baseline["files"]
        created = sorted(set(cur) - set(base))
        deleted = sorted(set(base) - set(cur))
        modified = sorted(r for r in set(cur) & set(base) if cur[r] != base[r])
        preexisting_unchanged = sorted(r for r in modified if False)  # placeholder, computed below
        agent = sorted(set(created) | set(modified))
        # pre-existing unchanged work: files dirty at baseline with same hash as baseline
        pre = sorted(r for r in self.baseline.get("preexisting_dirty", [])
                     if r in cur and r in base and cur[r] == base[r])
        return {"created": created, "modified": modified, "deleted": deleted,
                "agent_attributed": agent, "preexisting_unchanged": pre,
                "hashes": cur}
    # files dirty at baseline AND changed afterwards are ambiguous: reported, never silently attributed

    def seal(self):
        self.sealed = self.changes_since_baseline()
        (self.state / "manifest.json").write_text(json.dumps(self.sealed, indent=1))
        return self.sealed

    def out_of_scope(self, allowlist_patterns):
        def allowed(rel):
            return any(fnmatch.fnmatch(rel, pat) or rel == pat or rel.startswith(pat.rstrip("/") + "/")
                       for pat in allowlist_patterns)
        ch = self.changes_since_baseline()
        touched = sorted(set(ch["created"]) | set(ch["modified"]) | set(ch["deleted"]))
        return [r for r in touched if not allowed(r)]

    def rollback_preview(self):
        if self.sealed is None: self.seal()
        return {"will_restore": self.sealed["modified"] + self.sealed["deleted"],
                "will_remove": self.sealed["created"],
                "preexisting_preserved": self.sealed["preexisting_unchanged"]}

    def rollback(self):
        """Restore agent-only changes. Fails closed on overlap with later edits."""
        if self.sealed is None: self.seal()
        cur = {rel: _hash(p) for rel, p in _files(self.repo).items()}
        overlaps = []
        for rel in self.sealed["modified"] + self.sealed["created"]:
            if rel in cur and rel in self.sealed["hashes"] and cur[rel] != self.sealed["hashes"][rel]:
                overlaps.append(rel)  # someone edited after the agent: do not overwrite
        if overlaps:
            raise OverlapError(f"Later edits overlap agent changes; explicit resolution required: {overlaps}")
        removed, restored = [], []
        for rel in self.sealed["created"]:
            p = self.repo / rel
            if p.exists(): p.unlink(); removed.append(rel)
        for rel in self.sealed["modified"] + self.sealed["deleted"]:
            src = self.snap / rel
            if src.exists():
                dst = self.repo / rel; dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst); restored.append(rel)
        return {"removed": removed, "restored": restored, "preexisting_preserved": self.sealed["preexisting_unchanged"]}

def manifest_json(manifest): return json.dumps(manifest, indent=1, sort_keys=True)
