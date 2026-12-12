import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from spendledger import aggregate, evaluate_budgets, parse_claude_file, parse_codex_file, save_budget

NOW = 1797060000  # fixed "now" for window tests (2026-12-12-ish)

def write_claude(path):
    rows = [
        {"timestamp": "2026-12-11T10:00:00Z", "cwd": "/work/alpha",
         "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 1000000, "output_tokens": 100000, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}},
        {"timestamp": "2026-12-11T11:00:00Z", "cwd": "/work/alpha",
         "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 1000000, "output_tokens": 0, "cache_read_input_tokens": 1000000, "cache_creation_input_tokens": 0}}},
        {"timestamp": "2020-01-01T00:00:00Z", "cwd": "/work/old",
         "message": {"model": "claude-sonnet-4-5", "usage": {"input_tokens": 999, "output_tokens": 999}}},
        {"not": "usage at all"},
    ]
    Path(path).write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n")

def write_codex(path):
    rows = [
        {"type": "session_meta", "payload": {"cwd": "/work/beta"}},
        {"type": "token_usage_record", "timestamp": "2026-12-11T12:00:00Z",
         "payload": {"model": "gpt-x", "usage": {"input_tokens": 5000, "output_tokens": 500, "cached_input_tokens": 1000, "cache_write_input_tokens": 0},
                     "thread_token_usage": {"input_tokens": 999999}}},  # must NOT be counted
    ]
    Path(path).write_text("\n".join(json.dumps(r) for r in rows) + "\n")

class TestSpendLedger(unittest.TestCase):
    def test_parse_claude(self):
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "c.jsonl"); write_claude(f)
            ev = parse_claude_file(f)
            self.assertEqual(len(ev), 3)
            self.assertEqual(ev[0]["project"], "alpha")
            self.assertEqual(ev[1]["cache_read"], 1000000)

    def test_parse_codex_ignores_thread_totals(self):
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "x.jsonl"); write_codex(f)
            ev = parse_codex_file(f)
            self.assertEqual(len(ev), 1)
            self.assertEqual(ev[0]["input"], 5000)
            self.assertEqual(ev[0]["project"], "beta")

    def test_aggregate_cost_and_window(self):
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "c.jsonl"); write_claude(f)
            rep = aggregate(parse_claude_file(f), days=30, now=NOW)
            alpha = next(r for r in rep["projects"] if r["project"] == "alpha")
            # sonnet: 2M input *$3 + 0.1M output *$15 + 1M cacheR *$0.3 = 6 + 1.5 + 0.3 = 7.8
            self.assertAlmostEqual(alpha["est_cost_usd"], 7.8, places=6)
            self.assertNotIn("old", [r["project"] for r in rep["projects"]])

    def test_unknown_model_costs_none(self):
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "x.jsonl"); write_codex(f)
            rep = aggregate(parse_codex_file(f), days=None, now=NOW)
            beta = rep["projects"][0]
            self.assertEqual(beta["unknown_cost_events"], 1)
            self.assertEqual(beta["est_cost_usd"], 0.0)
            self.assertEqual(beta["input"], 5000)  # tokens still counted

    def test_budgets_warn_over_ok(self):
        rep = {"projects": [{"project": "alpha", "est_cost_usd": 7.8}]}
        rows = {r["project"]: r for r in evaluate_budgets(rep, {"alpha": 10.0, "beta": 5.0})}
        self.assertEqual(rows["alpha"]["status"], "ok")     # 7.8/10 = 78% → ok
        rows2 = {r["project"]: r for r in evaluate_budgets(rep, {"alpha": 9.0})}
        self.assertEqual(rows2["alpha"]["status"], "warn")  # 86.7%
        rows3 = {r["project"]: r for r in evaluate_budgets(rep, {"alpha": 7.0})}
        self.assertEqual(rows3["alpha"]["status"], "over")

    def test_save_budget_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "b.json")
            save_budget(f, "alpha", 25)
            self.assertEqual(json.loads(Path(f).read_text()), {"alpha": 25.0})

if __name__ == "__main__": unittest.main()
