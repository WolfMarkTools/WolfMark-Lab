import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import reproproof as rp

class TestReproProof(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        (self.d / "always_fail.py").write_text("raise AssertionError('boom')\n")
        (self.d / "counter.py").write_text(
            "from pathlib import Path\np=Path('count.txt')\n"
            "n=int(p.read_text()) if p.exists() else 0\np.write_text(str(n+1))\n"
            "raise SystemExit(0 if n%2 else 1)\n")  # alternates fail/pass across processes

    def test_deterministic_reproduction_proven(self):
        r = rp.build_report("FAILED test_x - AssertionError", [sys.executable, "always_fail.py"], cwd=self.d, runs=3)
        self.assertTrue(r["reproduction_proven"]); self.assertEqual(r["classification"], "code-failure")

    def test_flaky_needs_isolated_reruns(self):
        r = rp.build_report("FAILED something", [sys.executable, "counter.py"], cwd=self.d, runs=4)
        self.assertTrue(r["flaky_labelled"]); self.assertFalse(r["reproduction_proven"])

    def test_infrastructure_not_code_defect(self):
        r = rp.build_report("##[error]Process completed with exit code 1 - operation was canceled; runner image pull failed",
                            [sys.executable, "always_fail.py"], cwd=self.d)
        self.assertEqual(r["classification"], "infrastructure"); self.assertIsNone(r["baseline"])

    def test_repair_verified_and_redaction(self):
        (self.d / "always_fail.py").write_text("print('ok')\n")
        v = rp.verify_repair([sys.executable, "always_fail.py"], cwd=self.d)
        self.assertTrue(v["repair_verified"])
        self.assertNotIn("hunter2", rp.redact("password=hunter2"))

if __name__ == "__main__": unittest.main()
