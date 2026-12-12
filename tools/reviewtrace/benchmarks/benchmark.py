"""#14 ReviewTrace benchmark.
Part A: labelled finding set across 6 PR scenarios (ground truth by construction:
true tool-backed defects vs noise classes the issue names). Metrics for
ReviewTrace vs emit-all vs cap-only baselines.
Part B: real bot review comments on WolfMark-Lab PR #30 passed through the same
filter rules (labels = my disclosed judgement from reading them; these are
LLM bot findings, not tool diagnostics -- retention here tests the filter only).
"""
import json, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from reviewtrace import review

def F(path, line, kind, ev, conf, sev="high", tool="pytest"):
    return {"path": path, "line": line, "kind": kind, "evidence": ev, "confidence": conf,
            "severity": sev, "tool": tool, "message": f"{kind} at {path}:{line}"}

# (finding, is_true_defect, is_duplicate_of_true)
def scenario(name, files, items):
    return {"name": name, "files": set(files), "items": items}

SCEN = [
 scenario("payment", ["src/pay.py"], [
    (F("src/pay.py",42,"test-failure","test_pay.py::test_no_charge FAILED",0.95,"critical"), True, False),
    (F("src/pay.py",42,"test-failure","test_pay.py::test_no_charge FAILED",0.95,"critical"), True, True),
    (F("src/pay.py",77,"tool-diagnostic","mypy: incompatible types",0.88), True, False),
    (F("src/pay.py",3,"style","ruff E501 line too long",0.99,"low","ruff"), False, False),
    (F("src/pay.py",10,"nit","prefer pathlib here",0.9,"low","reviewer"), False, False),
    (F("src/pay.py",55,"test-failure","",0.9), False, False),               # speculative, no evidence
    (F("src/pay.py",61,"tool-diagnostic","eslint no-unused-vars",0.4,"low","eslint"), False, False),  # low conf
 ]),
 scenario("api", ["src/api.py","src/auth.py"], [
    (F("src/api.py",12,"type-error","tsc TS2345 argument type",0.92,"critical","tsc"), True, False),
    (F("src/auth.py",88,"test-failure","test_auth.py::test_expired FAILED",0.9), True, False),
    (F("src/api.py",30,"tool-diagnostic","semgrep rule sql-injection",0.81), True, False),
    (F("src/api.py",31,"tool-diagnostic","semgrep rule sql-injection",0.81), True, True),
    (F("src/api.py",5,"style","prettier formatting",0.98,"low","prettier"), False, False),
    (F("src/auth.py",9,"style","naming convention",0.95,"low","reviewer"), False, False),
    (F("src/auth.py",44,"tool-diagnostic","",0.85), False, False),
    (F("src/auth.py",45,"tool-diagnostic","",0.7), False, False),
    (F("other/legacy.py",1,"test-failure","legacy test FAILED",0.9), False, False),  # off-diff
 ]),
 scenario("ui", ["src/ui.ts"], [
    (F("src/ui.ts",20,"type-error","tsc TS2532 possibly undefined",0.86), True, False),
    (F("src/ui.ts",64,"tool-diagnostic","eslint no-floating-promises",0.78), True, False),
    (F("src/ui.ts",2,"style","import order",0.97,"low","eslint"), False, False),
    (F("src/ui.ts",3,"style","line length",0.97,"low","eslint"), False, False),
    (F("src/ui.ts",4,"nit","comment wording",0.9,"low","reviewer"), False, False),
    (F("src/ui.ts",90,"tool-diagnostic","a11y hint unconfirmed",0.35,"low","axe"), False, False),
 ]),
 scenario("data", ["src/etl.py"], [
    (F("src/etl.py",15,"test-failure","test_etl.py FAILED KeyError",0.93,"critical"), True, False),
    (F("src/etl.py",52,"tool-diagnostic","mypy: return type mismatch",0.84), True, False),
    (F("src/etl.py",71,"tool-diagnostic","ruff BUG suspicious loop",0.8), True, False),
    (F("src/etl.py",71,"tool-diagnostic","ruff BUG suspicious loop",0.8), True, True),
    (F("src/etl.py",8,"style","docstring style",0.96,"low","ruff"), False, False),
    (F("src/etl.py",19,"tool-diagnostic","",0.88), False, False),
    (F("src/etl.py",20,"nit","variable name",0.92,"low","reviewer"), False, False),
    (F("docs/old.py",3,"test-failure","old test FAILED",0.9), False, False),
 ]),
 scenario("auth", ["src/session.py"], [
    (F("src/session.py",33,"test-failure","test_session.py::test_fixation FAILED",0.94,"critical"), True, False),
    (F("src/session.py",58,"tool-diagnostic","semgrep weak-random",0.83), True, False),
    (F("src/session.py",59,"tool-diagnostic","semgrep weak-random",0.83), True, True),
    (F("src/session.py",6,"style","trailing whitespace",0.99,"low","reviewer"), False, False),
    (F("src/session.py",70,"tool-diagnostic","",0.75), False, False),
 ]),
 scenario("clean-refactor", ["src/clean.py"], [
    (F("src/clean.py",1,"style","formatting",0.98,"low","prettier"), False, False),
    (F("src/clean.py",2,"style","formatting",0.98,"low","prettier"), False, False),
    (F("src/clean.py",3,"nit","rename suggestion",0.9,"low","reviewer"), False, False),
    (F("src/clean.py",4,"tool-diagnostic","",0.8), False, False),
    (F("src/clean.py",5,"tool-diagnostic","unconfirmed hint",0.3,"low","linter"), False, False),
 ]),
]

def metrics(emitted_flags):
    # emitted_flags: list of (is_true, is_dup) for emitted items; totals computed by caller
    tp = sum(1 for t, d in emitted_flags if t and not d)
    fp = sum(1 for t, d in emitted_flags if not t or d)
    return tp, fp

def run_arm(mode):
    TP=FP=FN=TN=0; emitted=0; total_noise=0; total_true_unique=0
    for sc in SCEN:
        findings = [f for f,_,_ in sc["items"]]
        labels = {(f["path"], f["line"], f["kind"]): (t, d) for f, t, d in sc["items"]}
        # duplicates share the key: first occurrence wins in spike dedupe; label emitted by position instead
        if mode == "reviewtrace":
            rep = review(findings, changed_files=sc["files"])
            kept_keys = [(f["path"], f["line"], f["kind"]) for f in rep["findings"]]
        elif mode == "emit-all":
            kept_keys = [(f["path"], f["line"], f["kind"]) for f in findings]
        else:  # cap-only: first 5 as given
            kept_keys = [(f["path"], f["line"], f["kind"]) for f in findings[:5]]
        # positional matching: walk items, consume kept_keys multiset
        from collections import Counter
        pool = Counter(kept_keys)
        for f, t, d in sc["items"]:
            k = (f["path"], f["line"], f["kind"])
            is_kept = pool.get(k, 0) > 0
            if is_kept: pool[k] -= 1
            if t and not d: total_true_unique += 1
            if not t or d: total_noise += 1  # FPR denominator: every non-unique-defect item (noise + duplicate copies)
            if is_kept:
                emitted += 1
                if t and not d: TP += 1
                else: FP += 1
            else:
                if t and not d: FN += 1
                else: TN += 1
    prec = TP/(TP+FP) if TP+FP else 1.0
    rec = TP/total_true_unique if total_true_unique else 1.0
    fpr = FP/total_noise if total_noise else 0.0
    return {"arm": mode, "emitted": emitted, "TP": TP, "FP": FP, "FN": FN, "TN": TN,
            "precision": round(prec,3), "recall": round(rec,3), "false_positive_rate": round(fpr,3),
            "true_unique_defects": total_true_unique, "noise_items": total_noise}

# ---- Part B: real PR #30 bot comments through the filter rules ----
def part_b():
    req = urllib.request.Request("https://api.github.com/repos/WolfMarkTools/WolfMark-Lab/pulls/30/comments?per_page=100",
                                 headers={"Accept":"application/vnd.github+json","User-Agent":"wolfmark-round2-local"})
    with urllib.request.urlopen(req, timeout=30) as r: comments = json.load(r)
    findings, meta = [], []
    for c in comments:
        body = c.get("body") or ""
        has_code = "```" in body
        badge = "P1" if "P1 Badge" in body else ("P2" if "P2 Badge" in body else "Minor")
        conf = {"P1":0.95, "P2":0.8, "Minor":0.65}[badge]
        f = {"path": c.get("path"), "line": c.get("line") or c.get("original_line") or 1,
             "kind": "tool-diagnostic", "evidence": "code block in comment" if has_code else "",
             "confidence": conf, "severity": "high" if badge=="P1" else "medium",
             "tool": c["user"]["login"], "message": body.splitlines()[0][:120] if body.splitlines() else ""}
        findings.append(f); meta.append({"author": c["user"]["login"], "badge": badge, "has_code_block": has_code,
                                         "path": f["path"], "line": f["line"]})
    rep = review(findings, min_confidence=0.6)
    return {"total_bot_comments": len(findings), "retained": rep["counts"]["emitted"],
            "dropped": rep["counts"]["dropped"], "items": meta,
            "dropped_reasons": [d.get("dropped_reason") for d in rep["dropped"]]}

if __name__ == "__main__":
    results = {a: run_arm(a) for a in ("reviewtrace", "emit-all", "cap-only")}
    b = part_b()
    out = Path(__file__).parent / "benchmark-results.json"
    out.write_text(json.dumps({"partA": results, "partB_pr30_bot_comments": b}, indent=1))
    for a, r in results.items():
        print(a, r)
    print("partB:", {k: b[k] for k in ("total_bot_comments","retained","dropped","dropped_reasons")})
    print("wrote", out)
