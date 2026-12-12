"""Release Captain spike: evidence-backed release PREFLIGHT (never publishes).

Detects repo tooling, verifies git cleanliness, version/changelog alignment,
package contents (npm pack --dry-run where available) for secret-like files,
licence presence, and records build/test evidence or marks it unproven.
Always stops before tag/publish. Stdlib only.
"""
import fnmatch, json, re, shutil, subprocess
from pathlib import Path

SECRET_PATTERNS = [".env", ".env.*", "*.pem", "*.key", "id_rsa*", "*credentials*", "*.p12"]
def is_secret_like(rel):
    name = Path(rel).name
    return any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel, p) for p in SECRET_PATTERNS)

def git_clean(root):
    try:
        out = subprocess.run(["git", "-C", str(root), "status", "--porcelain"],
                             capture_output=True, text=True, timeout=30)
        if out.returncode != 0: return None, "not a git repo"
        return out.stdout.strip() == "", out.stdout.strip()
    except Exception as e:
        return None, str(e)

def package_version(root):
    pkg = Path(root) / "package.json"
    if pkg.exists():
        try: return json.loads(pkg.read_text()).get("version")
        except Exception: return None
    py = Path(root) / "pyproject.toml"
    if py.exists():
        m = re.search(r'^version\s*=\s*"([^"]+)"', py.read_text(), re.M)
        return m.group(1) if m else None
    return None

def changelog_versions(root):
    cl = Path(root) / "CHANGELOG.md"
    if not cl.exists(): return []
    return re.findall(r"^#{1,3}\s+\[?v?(\d+\.\d+\.\d+)", cl.read_text(), re.M)

def npm_pack_contents(root):
    if not shutil.which("npm") or not (Path(root) / "package.json").exists():
        return None
    p = subprocess.run(["npm", "pack", "--dry-run", "--json"], cwd=root,
                       capture_output=True, text=True, timeout=120)
    if p.returncode != 0: return None
    try:
        data = json.loads(p.stdout)
        return [f["path"] for f in data[0].get("files", [])]
    except Exception:
        return None

def tracked_files(root):
    p = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard"],
                       capture_output=True, text=True, timeout=30)
    if p.returncode != 0: return None
    return [l for l in p.stdout.splitlines() if l.strip()]

def build_packet(root, evidence=None, proposed_version=None):
    root = Path(root)
    findings = []
    clean, detail = git_clean(root)
    if clean is False: findings.append({"kind": "dirty-git", "severity": "high", "evidence": detail[:500]})
    if clean is None: findings.append({"kind": "git-unproven", "severity": "medium", "evidence": str(detail)})
    ver = package_version(root); cl = changelog_versions(root)
    if ver and cl and ver != cl[0]:
        findings.append({"kind": "version-changelog-mismatch", "severity": "high",
                         "evidence": f"package version {ver} != latest changelog {cl[0]}"})
    if not ver: findings.append({"kind": "version-unproven", "severity": "medium", "evidence": "no package version detected"})
    contents = npm_pack_contents(root)
    contents_source = "npm pack --dry-run"
    if contents is None:
        contents = tracked_files(root) or []
        contents_source = "git ls-files (npm pack unavailable)"
    secrets = [f for f in contents if is_secret_like(f)]
    if secrets: findings.append({"kind": "secret-like-file-in-package", "severity": "high", "evidence": ", ".join(secrets)})
    has_licence = any((root / n).exists() for n in ("LICENSE", "LICENSE.md", "LICENCE", "COPYING"))
    if not has_licence: findings.append({"kind": "missing-licence", "severity": "medium", "evidence": "no LICENSE/COPYING at repo root"})
    ev = evidence if evidence is not None else {"status": "unproven", "note": "no WolfMark Verify evidence supplied"}
    return {"repo": str(root), "version": ver, "proposed_version": proposed_version,
            "changelog_latest": cl[0] if cl else None, "git_clean": clean,
            "package_contents_source": contents_source, "package_contents": contents,
            "findings": findings, "evidence": ev,
            "readiness": "blocked" if any(f["severity"] == "high" for f in findings) else "ready-for-approval",
            "stops_before_publish": True,
            "publish_action": "NONE - separate explicit approval required for tag/publish"}

def packet_markdown(p):
    lines = [f"# Release packet — {p['repo']}", "",
             f"- Version: {p['version']} (proposed: {p['proposed_version']})",
             f"- Changelog latest: {p['changelog_latest']}", f"- Git clean: {p['git_clean']}",
             f"- Readiness: **{p['readiness']}**", f"- Evidence: {p['evidence'].get('status')}",
             f"- Stops before publish: {p['stops_before_publish']} ({p['publish_action']})", "",
             "## Findings"]
    lines += [f"- [{f['severity']}] {f['kind']}: {f['evidence']}" for f in p["findings"]] or ["- none"]
    lines += ["", "## Package contents", *[f"- {f}" for f in p["package_contents"]]]
    return "\n".join(lines) + "\n"
