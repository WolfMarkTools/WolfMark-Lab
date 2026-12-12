import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from timeledger import agent_minutes_from_sessions, heartbeat, log_minutes, report, write_csv

class TestTimeLedger(unittest.TestCase):
    def test_heartbeat_gap_and_cap(self):
        with tempfile.TemporaryDirectory() as d:
            s = str(Path(d) / "ev.jsonl")
            heartbeat(s, "alpha", client="Acme", at="2026-12-12T10:00:00Z")
            heartbeat(s, "alpha", client="Acme", at="2026-12-12T10:10:00Z")   # +10 min
            heartbeat(s, "alpha", client="Acme", at="2026-12-12T13:10:00Z")   # +3h → capped 15
            rows = report(json.loads("[" + ",".join(Path(s).read_text().splitlines()) + "]"))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["total_minutes"], 25.0)
            self.assertEqual(rows[0]["client"], "Acme")

    def test_manual_and_sources(self):
        with tempfile.TemporaryDirectory() as d:
            s = str(Path(d) / "ev.jsonl")
            log_minutes(s, "beta", 45, client="Globex", at="2026-12-12T09:00:00Z")
            ev = [json.loads(x) for x in Path(s).read_text().splitlines()]
            rows = report(ev)
            self.assertEqual(rows[0]["total_minutes"], 45.0)
            self.assertEqual(rows[0]["by_source"]["manual"], 45.0)

    def test_agent_minutes_from_claude_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / "claude" / "proj"; proj.mkdir(parents=True)
            rows = [
                {"timestamp": "2026-12-12T10:00:00Z", "cwd": "/work/gamma"},
                {"timestamp": "2026-12-12T10:01:00Z", "cwd": "/work/gamma"},
                {"timestamp": "2026-12-12T10:10:00Z", "cwd": "/work/gamma"},  # 9 min gap → capped 2
            ]
            (proj / "s.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
            got = agent_minutes_from_sessions(claude_dir=str(Path(d) / "claude"))
            self.assertEqual(got, [("gamma", 3.0)])  # 1 + capped 2

    def test_csv_export(self):
        with tempfile.TemporaryDirectory() as d:
            s = str(Path(d) / "ev.jsonl")
            log_minutes(s, "beta", 30, client="Globex")
            ev = [json.loads(x) for x in Path(s).read_text().splitlines()]
            out = str(Path(d) / "r.csv")
            write_csv(report(ev), out)
            text = Path(out).read_text()
            self.assertIn("beta,Globex,30.0", text)
            self.assertIn("manual_minutes", text)

    def test_store_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            s = str(Path(d) / "deep" / "ev.jsonl")
            e = heartbeat(s, "alpha", at="2026-12-12T10:00:00Z")
            self.assertTrue(Path(s).exists())
            self.assertEqual(e["project"], "alpha")

if __name__ == "__main__": unittest.main()
