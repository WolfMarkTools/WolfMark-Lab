"""Evaluate real-browser observations through the #19 spike evidence rules."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ui_proof as up

HERE = Path(__file__).parent
obs = json.loads((HERE / "observations.json").read_text())

JOURNEY = {
    "name": "checkout",
    "masked_regions": [],
    "criteria": [
        {"kind": "visible", "text": "Pay now"},
        {"kind": "interaction", "text": "Payment confirmed"},
        {"kind": "console-clean"},
        {"kind": "network-ok", "network": "/api/pay"},
    ],
}

results = {}
for j in obs["journeys"]:
    ev = up.evaluate(JOURNEY, {
        "dom_text": j["dom_text"], "screenshot_taken": j["screenshot_taken"],
        "interacted": j["interacted"], "console_errors": j["console_errors"],
        "failed_requests": j["failed_requests"], "viewport": j["viewport"],
    })
    # interaction criterion in spike checks obs.interacted; also require post-click DOM text
    if "Payment confirmed" not in j["dom_text"]:
        ev["pass"] = False
    results[f"{j['route']}@{j['viewport']}"] = {
        "pass": ev["pass"], "interacted": j["interacted"],
        "screenshot": j["screenshot"], "console_errors": j["console_errors"],
        "failed_requests": j["failed_requests"],
        "criterion_results": [{"kind": c["criterion"]["kind"], "pass": c["pass"], "reasons": c["reasons"]} for c in ev["results"]],
    }

expect = {
    "/good@desktop": True, "/good@mobile": True,
    "/broken@desktop": False, "/broken@mobile": False,   # HTTP 200, builds fine, UI criterion still fails
    "/noisy@desktop": False, "/noisy@mobile": False,     # interaction works but console+network fail the proof
}
checks = {k: (results[k]["pass"] == v) for k, v in expect.items()}
out = {"browser": "Chromium headless shell via playwright-core 1.57.0 (/opt/playwright)",
       "results": results, "expectations_met": checks, "all_expectations_met": all(checks.values())}
(HERE / "ui-proof-results.json").write_text(json.dumps(out, indent=1))
for k, v in results.items():
    print(k, "PASS" if v["pass"] else "FAIL", "| expected:", "PASS" if expect[k] else "FAIL",
          "| ok:", checks[k], "| interacted:", v["interacted"])
print("ALL EXPECTATIONS MET:", out["all_expectations_met"])
