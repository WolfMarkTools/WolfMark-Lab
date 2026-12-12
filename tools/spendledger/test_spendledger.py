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

    def test_token_count_only_rollout_parsed(self):
        # Regression (P1): rollouts recording usage only as token_count
        # snapshots yielded zero events.
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "x.jsonl")
            rows = [
                {"type": "session_meta", "payload": {"cwd": "/work/beta"}},
                {"type": "event_msg", "timestamp": "2026-12-11T12:00:00Z",
                 "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 7000, "output_tokens": 300, "cached_input_tokens": 2000, "cache_write_input_tokens": 0}, "total_token_usage": {"input_tokens": 7000, "output_tokens": 300, "cached_input_tokens": 2000, "cache_write_input_tokens": 0}}}},
                {"type": "event_msg", "timestamp": "2026-12-11T12:05:00Z",
                 "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 1000, "output_tokens": 100, "cached_input_tokens": 0, "cache_write_input_tokens": 0}, "total_token_usage": {"input_tokens": 8000, "output_tokens": 400, "cached_input_tokens": 2000, "cache_write_input_tokens": 0}}}},
            ]
            Path(f).write_text("\n".join(json.dumps(r) for r in rows))
            ev = parse_codex_file(f)
            self.assertEqual(len(ev), 2)
            self.assertEqual(sum(e["input"] for e in ev), 8000)  # last_* deltas, not totals
            self.assertEqual(ev[0]["project"], "beta")

    def test_repeated_snapshots_counted_once(self):
        # Follow-up regression (P1): rate-limit-only updates repeat the
        # same cumulative snapshot; counting each double-counts turns.
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "x.jsonl")
            snap = {"type": "event_msg", "timestamp": "2026-12-11T12:00:00Z",
                    "payload": {"type": "token_count", "info": {
                        "last_token_usage": {"input_tokens": 1000, "output_tokens": 10},
                        "total_token_usage": {"input_tokens": 1000, "output_tokens": 10}}}}
            rows = [snap, {**snap, "timestamp": "2026-12-11T12:01:00Z"}]
            Path(f).write_text("\n".join(json.dumps(r) for r in rows))
            ev = parse_codex_file(f)
            self.assertEqual(sum(e["input"] for e in ev), 1000)

    def test_identical_usage_in_consecutive_turns_counts_twice(self):
        # Follow-up regression (P2): last-usage dedupe must not persist
        # across turns — two turns with identical counts are two usages.
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "x.jsonl")
            snap = {"type": "event_msg", "timestamp": "2026-12-11T12:00:00Z",
                    "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 1000, "output_tokens": 10}}}}
            rows = [{"type": "turn_context", "payload": {"model": "gpt-test-1"}}, snap,
                    {"type": "turn_context", "payload": {"model": "gpt-test-1"}},
                    {**snap, "timestamp": "2026-12-11T12:05:00Z"}]
            Path(f).write_text("\n".join(json.dumps(r) for r in rows))
            ev = parse_codex_file(f)
            self.assertEqual(sum(e["input"] for e in ev), 2000)

    def test_turn_context_model_preserved_for_pricing(self):
        # Follow-up regression (P2): token_count snapshots carry no
        # model; the rollout's turn_context does, and pricing needs it.
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "x.jsonl")
            rows = [
                {"type": "turn_context", "payload": {"model": "gpt-test-1"}},
                {"type": "event_msg", "timestamp": "2026-12-11T12:00:00Z",
                 "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 1000000, "output_tokens": 0},
                                                              "total_token_usage": {"input_tokens": 1000000, "output_tokens": 0}}}},
            ]
            Path(f).write_text("\n".join(json.dumps(r) for r in rows))
            ev = parse_codex_file(f)
            self.assertEqual(ev[0]["model"], "gpt-test-1")
            rep = aggregate(ev, days=None, prices=[("gpt-test", {"input": 2.0, "output": 10.0, "cache_read": 0.0, "cache_write": 0.0})])
            self.assertAlmostEqual(rep["total_est_cost_usd"], 2.0)

    def test_mixed_rollout_not_double_counted(self):
        # Regression (P1 companion): files with token_usage_record must
        # not also count token_count snapshots for the same turns.
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "x.jsonl"); write_codex(f)
            rows = Path(f).read_text().splitlines()
            rows.append(json.dumps({"type": "event_msg", "timestamp": "2026-12-11T12:00:00Z",
                                    "payload": {"type": "token_count", "info": {"last_token_usage": {"input_tokens": 7777, "output_tokens": 1}}}}))
            Path(f).write_text("\n".join(rows))
            ev = parse_codex_file(f)
            self.assertEqual(len(ev), 1)
            self.assertEqual(ev[0]["input"], 5000)

    def test_month_filter_for_budgets(self):
        # Regression (P2): monthly budgets were judged on the rolling
        # window — November spend could blow a December budget.
        ev = [
            {"ts": "2026-11-25T10:00:00Z", "harness": "claude", "project": "alpha", "model": "claude-sonnet-4-5", "input": 20000000, "output": 0, "cache_read": 0, "cache_write": 0},
            {"ts": "2026-12-02T10:00:00Z", "harness": "claude", "project": "alpha", "model": "claude-sonnet-4-5", "input": 1000000, "output": 0, "cache_read": 0, "cache_write": 0},
        ]
        dec = aggregate(ev, days=None, month="2026-12")
        self.assertEqual(dec["projects"][0]["input"], 1000000)
        rows = evaluate_budgets(dec, {"alpha": 50.0})
        self.assertEqual(rows[0]["status"], "ok")  # $3 of $50 in December, not $60 rolling

    def test_collect_expands_home(self):
        # Regression (P2): collect("~/…") searched a literal ~ dir.
        import os
        from spendledger import collect
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / ".claude" / "projects" / "p"; proj.mkdir(parents=True)
            write_claude(str(proj / "c.jsonl"))
            old = os.environ.get("HOME")
            try:
                os.environ["HOME"] = d
                ev = collect("~/.claude/projects")
            finally:
                if old is None: os.environ.pop("HOME", None)
                else: os.environ["HOME"] = old
            self.assertEqual(len(ev), 3)

    def test_zero_budget_rejected_and_evaluated_over(self):
        # Regression (P2): $0 budget silently reported ok forever.
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                save_budget(str(Path(d) / "b.json"), "alpha", 0)
        rep = {"projects": [{"project": "alpha", "est_cost_usd": 3.0}]}
        rows = evaluate_budgets(rep, {"alpha": 0})
        self.assertEqual(rows[0]["status"], "over")
        rows0 = evaluate_budgets({"projects": []}, {"alpha": 0})
        self.assertEqual(rows0[0]["status"], "ok")

    def test_save_budget_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            f = str(Path(d) / "b.json")
            save_budget(f, "alpha", 25)
            self.assertEqual(json.loads(Path(f).read_text()), {"alpha": 25.0})

if __name__ == "__main__": unittest.main()
