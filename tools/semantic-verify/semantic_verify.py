"""Semantic Verify spike: repo-aware verify planning + structured evidence.

Detects Python / TypeScript-JavaScript / .NET markers, orders checks
cheap-first, runs them, and returns structured findings with provenance.
Includes bounded repair attempts and TDD red-before-green evidence checks.
Stdlib only. Spike v1: no LSP, no toolchain auto-install.
"""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path

def _detect(root: Path):
    checks = []
    if (root / "pyproject.toml").exists() or (root / "setup.py").exists() or list(root.glob("*.py")):
        checks += [
            {"tool": "python-compile", "stage": 1, "cmd": [sys.executable, "-m", "compileall", "-q", "."]},
            {"tool": "pytest", "stage": 3, "cmd": [sys.executable, "-m", "pytest", "-q"]},
        ]
    pkg = root / "package.json"
    if pkg.exists():
        try:
            scripts = json.loads(pkg.read_text()).get("scripts", {})
        except Exception:
            scripts = {}
        for name, stage in [("typecheck", 1), ("lint", 1), ("build", 2), ("test", 3)]:
            alt = {"typecheck": "tsc --noEmit", "lint": "eslint .", "build": "build", "test": "test"}.get(name)
            # prefer npm script if defined; otherwise well-known direct cmd for typecheck/lint
            if name in scripts:
                checks.append({"tool": f"npm-{name}", "stage": stage, "cmd": ["npm", "run", name]})
            elif name == "typecheck":
                checks.append({"tool": "tsc", "stage": stage, "cmd": ["npx", "tsc", "--noEmit"]})
            elif name == "lint":
                checks.append({"tool": "eslint", "stage": stage, "cmd": ["npx", "eslint", "."]})
    if list(root.glob("*.csproj")) or list(root.glob("*.sln")):
        checks += [
            {"tool": "dotnet-build", "stage": 2, "cmd": ["dotnet", "build", "-v", "q", "--nologo"]},
            {"tool": "dotnet-test", "stage": 3, "cmd": ["dotnet", "test"]},
        ]
    checks.sort(key=lambda c: (c["stage"], c["tool"]))
    return checks

def plan(root):
    root = Path(root)
    return {"repo": str(root), "checks": _detect(root)}

def _run_one(root: Path, check):
    try:
        p = subprocess.run(check["cmd"], cwd=root, capture_output=True, text=True, timeout=120)
        return {"tool": check["tool"], "command": " ".join(check["cmd"]), "stage": check["stage"],
                "exit_code": p.returncode, "status": "pass" if p.returncode == 0 else "fail",
                "output_tail": (p.stdout + p.stderr)[-2000:]}
    except FileNotFoundError:
        return {"tool": check["tool"], "command": " ".join(check["cmd"]), "stage": check["stage"],
                "exit_code": None, "status": "unproven", "output_tail": "toolchain not available"}
    except subprocess.TimeoutExpired:
        return {"tool": check["tool"], "command": " ".join(check["cmd"]), "stage": check["stage"],
                "exit_code": None, "status": "fail", "output_tail": "timeout"}

def verify(root, stop_at_first_failure=True, only_stages=None):
    root = Path(root)
    results, proven = [], True
    for c in _detect(root):
        if only_stages is not None and c["stage"] not in only_stages:
            continue
        r = _run_one(root, c)
        results.append(r)
        if r["status"] == "unproven":
            proven = False
        if r["status"] == "fail" and stop_at_first_failure:
            break
    overall = "pass" if results and all(r["status"] == "pass" for r in results) else ("unproven" if not proven and all(r["status"] != "fail" for r in results) else "fail")
    return {"overall": overall, "results": results,
            "targeted_is_full_proof": False,
            "note": "A passing targeted/partial run is not promoted to full-task completion."}

def verify_with_budget(root, max_attempts, repair_fn=None):
    """Bounded repair loop: stops after max_attempts even if still failing."""
    attempts, history = 0, []
    while True:
        report = verify(root)
        history.append(report)
        if report["overall"] == "pass" or attempts >= max_attempts:
            return {"attempts": attempts, "report": report, "history": history,
                    "budget_exhausted": report["overall"] != "pass" and attempts >= max_attempts}
        attempts += 1
        if repair_fn:
            repair_fn(attempts, report)

# ---- TDD evidence -------------------------------------------------------
def _tree_hash(root: Path):
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts:
            h.update(str(p.relative_to(root)).encode()); h.update(p.read_bytes())
    return h.hexdigest()

def capture_red(root, cmd, out_path):
    root = Path(root)
    p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=120)
    rec = {"command": " ".join(cmd), "exit_code": p.returncode, "timestamp": time.time(),
           "tree_hash": _tree_hash(root), "phase": "red" if p.returncode != 0 else "not-red"}
    Path(out_path).write_text(json.dumps(rec, indent=1))
    return rec

def capture_green(root, cmd):
    root = Path(root)
    p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=120)
    return {"command": " ".join(cmd), "exit_code": p.returncode, "timestamp": time.time(),
            "tree_hash": _tree_hash(root), "phase": "green" if p.returncode == 0 else "not-green"}

def validate_tdd(red, green):
    ok = red["exit_code"] != 0 and green["exit_code"] == 0 and red["timestamp"] <= green["timestamp"] \
        and red["tree_hash"] != green["tree_hash"]
    return {"tdd_evidence_valid": bool(ok),
            "reason": "red failing run recorded before green passing run on a changed tree" if ok else
                      "requires recorded failing run first, then passing run after tree change"}
