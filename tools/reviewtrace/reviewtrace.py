"""ReviewTrace spike: evidence-grounded, capped, low-noise review output.

Consumes tool-backed findings (lint/test/typecheck diagnostics mapped to a
diff), drops style/nit findings and evidence-free speculation by default,
dedupes, sorts by severity then confidence, and enforces a hard cap.
Stdlib only. No auto-approve, no merge.
"""
SEV_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}

def review(findings, changed_files=None, max_findings=5, min_confidence=0.6, include_style=False):
    kept, dropped = [], []
    seen = []  # (path, kind, tool, line) -- near-duplicates: same tool+path+kind within 2 lines (benchmark #14 finding)
    for f in findings or []:
        reason = None
        if f.get("kind") in ("style", "nit") and not include_style: reason = "style suppressed by default"
        elif not f.get("evidence"): reason = "no evidence (speculation)"
        elif f.get("confidence", 0) < min_confidence: reason = "below confidence threshold"
        elif changed_files is not None and f.get("path") not in changed_files: reason = "path not in diff"
        if reason is None and any(p == f.get("path") and k == f.get("kind") and t == f.get("tool")
                                  and abs((ln or 0) - (f.get("line") or 0)) <= 2
                                  for p, k, t, ln in seen):
            reason = "duplicate"
        if reason:
            dropped.append({**f, "dropped_reason": reason}); continue
        seen.append((f.get("path"), f.get("kind"), f.get("tool"), f.get("line"))); kept.append(f)
    kept.sort(key=lambda f: (SEV_RANK.get(f.get("severity", "low"), 9), -f.get("confidence", 0)))
    capped, overflow = kept[:max_findings], kept[max_findings:]
    return {"findings": capped, "dropped": dropped + [{**f, "dropped_reason": "over finding cap"} for f in overflow],
            "counts": {"emitted": len(capped), "dropped": len(dropped) + len(overflow)},
            "auto_approve": False}

def render_markdown(report):
    lines = [f"## ReviewTrace — {report['counts']['emitted']} finding(s), {report['counts']['dropped']} dropped"]
    for f in report["findings"]:
        lines.append(f"\n### [{f['severity']}] {f['path']}:{f.get('line')} ({f.get('confidence')}) — {f.get('kind')}")
        lines.append(f"Impact: {f.get('message','')}")
        lines.append(f"Evidence: {f.get('evidence')}")
    return "\n".join(lines) + "\n"

def finding_from_tool(path, line, tool, message, evidence, severity="high", confidence=0.9, kind="tool-diagnostic"):
    return {"path": path, "line": line, "tool": tool, "message": message, "evidence": evidence,
            "severity": severity, "confidence": confidence, "kind": kind}
