import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from reviewtrace import review, finding_from_tool

class TestReviewTrace(unittest.TestCase):
    def setUp(self):
        self.real = finding_from_tool("src/pay.py", 42, "pytest", "charge runs before validation",
                                      "test_pay.py::test_no_charge_on_invalid FAILED", "critical", 0.95, "test-failure")
    def test_style_spam_suppressed_real_defect_kept(self):
        findings = [self.real] + [finding_from_tool("src/pay.py", i, "linter", "line length", "ruff E501",
                                                     "low", 0.99, "style") for i in (1, 2, 3)]
        r = review(findings, changed_files={"src/pay.py"})
        self.assertEqual(r["counts"]["emitted"], 1); self.assertEqual(r["findings"][0]["kind"], "test-failure")

    def test_cap_and_dedupe_and_evidence_required(self):
        dup = dict(self.real)
        spec = {"path": "src/pay.py", "line": 9, "severity": "high", "confidence": 0.9,
                "kind": "test-failure", "message": "maybe bug", "evidence": ""}
        many = [self.real, dup, spec] + [finding_from_tool("a.py", i, "pytest", f"fail {i}", "output", "high", 0.9, "test-failure") for i in range(10)]
        r = review(many, changed_files={"src/pay.py", "a.py"}, max_findings=5)
        self.assertLessEqual(r["counts"]["emitted"], 5)
        reasons = [d["dropped_reason"] for d in r["dropped"]]
        self.assertIn("duplicate", reasons); self.assertIn("no evidence (speculation)", reasons)

    def test_off_diff_path_dropped(self):
        off = finding_from_tool("other.py", 1, "pytest", "fail", "evidence", "high", 0.9)
        r = review([off], changed_files={"src/pay.py"})
        self.assertEqual(r["counts"]["emitted"], 0)

    def test_adjacent_line_duplicate_dropped(self):
        # benchmark finding: same tool/path/kind on neighbouring lines is one defect reported twice
        a = finding_from_tool("src/api.py", 30, "semgrep", "sql injection", "rule 1", "high", 0.81, "tool-diagnostic")
        b = finding_from_tool("src/api.py", 31, "semgrep", "sql injection", "rule 1", "high", 0.81, "tool-diagnostic")
        r = review([a, b], changed_files={"src/api.py"})
        self.assertEqual(r["counts"]["emitted"], 1)

if __name__ == "__main__": unittest.main()
