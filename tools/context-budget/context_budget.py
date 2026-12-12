"""Context Budget spike: advisory tool/MCP inventory + task-fit selection.

Estimates schema/token footprint of configured tools, recommends the
smallest relevant subset for a task within a budget, and enforces bounded
retries with diagnosis history. Advisory everywhere: automatic disabling
only where a host's config interface is verified (not claimed here).
Stdlib only. Fewer tokens is reported with success context, never as
success itself.
"""
import json, math, re

def est_tokens(tool):
    text = json.dumps(tool, sort_keys=True)
    return max(1, math.ceil(len(text) / 4))

def inventory(servers):
    """servers: [{name, tools:[{name, description?, parameters?}]}]"""
    out = []
    for s in servers:
        tools = []
        for t in s.get("tools", []):
            tools.append({"name": t.get("name"), "est_tokens": est_tokens(t),
                          "text": f"{t.get('name','')} {t.get('description','')}"})
        out.append({"server": s.get("name"), "tool_count": len(tools),
                    "est_tokens": sum(t["est_tokens"] for t in tools), "tools": tools})
    return {"servers": out, "total_est_tokens": sum(s["est_tokens"] for s in out),
            "total_tools": sum(s["tool_count"] for s in out)}

def _keywords(task):
    return {w for w in re.findall(r"[a-z][a-z0-9_]+", (task or "").lower())
            if len(w) > 2 and w not in {"the", "and", "for", "with", "please", "this", "that"}}

def recommend(task, servers, budget_tokens):
    inv = inventory(servers)
    kw = _keywords(task)
    scored = []
    for s in inv["servers"]:
        for t in s["tools"]:
            hay = t["text"].lower()
            score = sum(1 for k in kw if k in hay)
            scored.append({**t, "server": s["server"], "relevance": score})
    scored.sort(key=lambda t: (-t["relevance"], t["est_tokens"]))
    selected, used = [], 0
    for t in scored:
        if t["relevance"] == 0: continue
        if used + t["est_tokens"] > budget_tokens: continue
        selected.append(t); used += t["est_tokens"]
    all_names = {t["name"] for s in inv["servers"] for t in s["tools"]}
    return {"task": task, "selected": [{"server": t["server"], "tool": t["name"], "est_tokens": t["est_tokens"],
                                        "relevance": t["relevance"]} for t in selected],
            "est_tokens_selected": used, "est_tokens_all": inv["total_est_tokens"],
            "irrelevant_tools": sorted(all_names - {t["name"] for t in selected}),
            "mode": "advisory",
            "note": "Token saving is not a quality win: compare task success with/without before claiming benefit."}

class RetryBudget:
    def __init__(self, max_attempts=3, max_output_tokens=20000):
        self.max_attempts = max_attempts; self.max_output_tokens = max_output_tokens
        self.history = []
    def record_failure(self, diagnosis, output_tokens=0):
        self.history.append({"diagnosis": diagnosis, "output_tokens": output_tokens})
    def allow_retry(self):
        spent = sum(h["output_tokens"] for h in self.history)
        return len(self.history) < self.max_attempts and spent < self.max_output_tokens
    def stop_reason(self):
        if len(self.history) >= self.max_attempts: return f"attempt budget exhausted ({self.max_attempts})"
        return "output-token budget exhausted"
