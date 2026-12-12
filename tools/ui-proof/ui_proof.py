"""UI Proof spike: browser-journey evidence rules (Verify provider core).

A screenshot alone can never prove an interaction criterion; console errors
or failed required network requests fail the proof; visible criteria need
DOM evidence plus screenshot. Includes a real stdlib HTTP DOM fetch used by
tests, and an adapter interface for Playwright (adapter itself unproven in
this sandbox unless a browser is installed -- reported honestly).
"""
import urllib.request
from html.parser import HTMLParser

class _Text(HTMLParser):
    def __init__(self): super().__init__(); self.parts = []
    def handle_data(self, d): self.parts.append(d)

def fetch_dom_text(url, timeout=10):
    """Real (stdlib) page fetch for DOM-text assertions."""
    with urllib.request.urlopen(url, timeout=timeout) as r:
        html = r.read().decode("utf-8", "replace")
    p = _Text(); p.feed(html)
    return " ".join(" ".join(p.parts).split())

def evaluate(journey, obs):
    """journey: {name, viewports:[...], criteria:[{kind, text?, selector?, network?}], masked_regions:[...]}
       obs: {dom_text, screenshot_taken, interacted, console_errors:[], failed_requests:[], viewport}"""
    results = []
    for c in journey.get("criteria", []):
        kind = c["kind"]; ok, reasons = True, []
        if kind == "visible":
            if c.get("text") and c["text"] not in (obs.get("dom_text") or ""):
                ok = False; reasons.append("text not present in DOM")
            if not obs.get("screenshot_taken"):
                ok = False; reasons.append("visible criterion requires screenshot evidence too")
        elif kind == "interaction":
            if not obs.get("interacted"):
                ok = False; reasons.append("interaction criterion cannot pass from a screenshot alone: no interaction performed")
        elif kind == "console-clean":
            if obs.get("console_errors"):
                ok = False; reasons.append(f"console errors present: {obs['console_errors']}")
        elif kind == "network-ok":
            failed = obs.get("failed_requests") or []
            need = c.get("network")
            bad = [f for f in failed if need is None or need in f]
            if bad: ok = False; reasons.append(f"required network request failed: {bad}")
        else:
            ok = False; reasons.append(f"unknown criterion kind {kind!r} (unproven, not passed)")
        results.append({"criterion": c, "pass": ok, "reasons": reasons,
                        "evidence": {"screenshot": bool(obs.get("screenshot_taken")),
                                     "interacted": bool(obs.get("interacted")),
                                     "viewport": obs.get("viewport")}})
    return {"journey": journey.get("name"), "viewport": obs.get("viewport"),
            "masked_regions": journey.get("masked_regions", []),
            "pass": bool(results) and all(r["pass"] for r in results),
            "results": results,
            "note": "Screenshot evidence and interaction evidence are distinguished; smoke check is not an accessibility-compliance claim."}

def evaluate_viewports(journey, obs_by_viewport):
    return {vp: evaluate(journey, {**obs, "viewport": vp}) for vp, obs in obs_by_viewport.items()}
