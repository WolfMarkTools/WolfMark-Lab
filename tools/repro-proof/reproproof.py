"""ReproProof spike: failure -> durable failing fixture, locally first.

Classifies failure text (infra/cancelled vs code failure, first causal
failure), runs isolated reruns before anyone may say 'flaky', proves a
fixture fails at baseline, re-runs the exact reproduction after repair,
redacts secrets. Stdlib only; CI adapters behind the same report shape.
"""
import re, subprocess, sys
import sys as _sys
from pathlib import Path as _Path
_shared = _Path(__file__).resolve().parent.parent / "shared"
if _shared.exists() and str(_shared) not in _sys.path: _sys.path.insert(0, str(_shared))
from wolfmark_core import redact  # re-exported; single shared implementation

INFRA_PATTERNS = [r"runner.*image.*(pull|failed)|cannot connect to.*registry|503 Service Unavailable|"
                  r"\[error\]Process completed with exit code.*cancelled|operation was canceled|"
                  r"no space left on device|runner is offline|timed out.*acquir.*lock"]
CODE_PATTERNS = [r"AssertionError", r"FAILED\b", r"Error:|error TS\d+", r"Traceback \(most recent call last\)",
                 r"panic:", r"FAIL\s+\S+"]

def first_causal_failure(text):
    lines = (text or "").splitlines()
    for i, line in enumerate(lines):
        if re.search(r"FAILED|AssertionError|Traceback|error TS\d+|panic:", line):
            return {"line": i + 1, "text": line.strip()[:300]}
    errs = [l for l in lines if re.search(r"\bError\b", l)]
    return {"line": None, "text": errs[0].strip()[:300]} if errs else {"line": None, "text": None}

def classify_text(text):
    t = text or ""
    if any(re.search(p, t, re.I) for p in INFRA_PATTERNS):
        return {"classification": "infrastructure", "evidence": "infrastructure/cancellation signal in output"}
    if any(re.search(p, t) for p in CODE_PATTERNS):
        return {"classification": "code-failure", "first_causal": first_causal_failure(t)}
    return {"classification": "unresolved", "first_causal": first_causal_failure(t)}

def rerun(cmd, runs=3, cwd=None):
    results = []
    for _ in range(runs):  # isolated reruns: fresh process each time
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
        results.append({"exit_code": p.returncode, "pass": p.returncode == 0,
                        "output_tail": redact((p.stdout + p.stderr)[-800:])})
    passes = sum(r["pass"] for r in results)
    if passes == 0: cls = "deterministic-failure"
    elif passes == runs: cls = "deterministic-pass"
    else: cls = "flaky-candidate-isolated-reruns"
    return {"runs": results, "passes": passes, "total": runs, "classification": cls}

def build_report(failure_text, repro_cmd, cwd=None, runs=3):
    c = classify_text(failure_text)
    baseline = rerun(repro_cmd, runs=runs, cwd=cwd) if c["classification"] != "infrastructure" else None
    return {"classification": c["classification"],
            "first_causal_failure": c.get("first_causal"),
            "reproduction_command": " ".join(repro_cmd) if isinstance(repro_cmd, list) else repro_cmd,
            "baseline": baseline,
            "reproduction_proven": bool(baseline and baseline["classification"] == "deterministic-failure"),
            "flaky_labelled": bool(baseline and baseline["classification"].startswith("flaky")),
            "note": "Flaky is only labelled after isolated reruns with mixed results; a single pass/fail flip proves nothing.",
            "failure_text_redacted": redact(failure_text)[:800]}

def verify_repair(repro_cmd, cwd=None, runs=2):
    after = rerun(repro_cmd, runs=runs, cwd=cwd)
    return {"after_repair": after, "repair_verified": after["classification"] == "deterministic-pass"}
