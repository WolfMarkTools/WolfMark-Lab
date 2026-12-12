import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import semantic_verify as sv

class TestSemanticVerify(unittest.TestCase):
    def _pyrepo(self, code):
        d = Path(tempfile.mkdtemp())
        (d / "pyproject.toml").write_text("[project]\nname='x'\n")
        (d / "app.py").write_text(code)
        (d / "test_app.py").write_text("from app import value\ndef test_value():\n    assert value()==42\n")
        return d

    def test_plan_orders_compile_before_pytest(self):
        d = self._pyrepo("def value():\n    return 42\n")
        tools = [c["tool"] for c in sv.plan(d)["checks"]]
        self.assertLess(tools.index("python-compile"), tools.index("pytest"))

    def test_wrong_import_caught_structured(self):
        d = self._pyrepo("import does_not_exist_xyz\ndef value():\n    return 42\n")
        r = sv.verify(d)
        self.assertEqual(r["overall"], "fail")
        self.assertFalse(r["targeted_is_full_proof"])
        self.assertTrue(any(x["status"] == "fail" for x in r["results"]))

    def test_bounded_repair_stops(self):
        d = self._pyrepo("def value():\n    return 1\n")
        calls = []
        out = sv.verify_with_budget(d, max_attempts=2, repair_fn=lambda a, rep: calls.append(a))
        self.assertEqual(out["attempts"], 2); self.assertTrue(out["budget_exhausted"])
        self.assertEqual(len(calls), 2)

    def test_tdd_red_before_green(self):
        d = self._pyrepo("def value():\n    return 1\n")
        red_path = d / "red.json"
        red = sv.capture_red(d, [sys.executable, "-m", "pytest", "-q"], red_path)
        self.assertNotEqual(red["exit_code"], 0)
        (d / "app.py").write_text("def value():\n    return 42\n")
        green = {"exit_code": 0, "timestamp": red["timestamp"] + 1, "tree_hash": "different"}
        # authoring-a-passing-test after the fact is not red evidence:
        bad_red = dict(red, exit_code=0)
        self.assertFalse(sv.validate_tdd(bad_red, green)["tdd_evidence_valid"])
        self.assertTrue(sv.validate_tdd(red, green)["tdd_evidence_valid"])

if __name__ == "__main__": unittest.main()
