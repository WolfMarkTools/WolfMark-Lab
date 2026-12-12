import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import adr_governance as ag

class TestADR(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()); d = self.root / "docs" / "adr"; d.mkdir(parents=True)
        (d / "0001-api-versioning.md").write_text(
            "---\ntitle: API versioning\nstatus: accepted\npaths: [src/api/**]\nforbidden: [v1_endpoint]\n---\n# API\nUse /v2.\n")
        (d / "0002-billing.md").write_text(
            "---\ntitle: Billing provider\nstatus: accepted\npaths: [src/billing/**]\n---\n# Billing\n")
        (d / "0003-draft.md").write_text(
            "---\ntitle: Draft thing\nstatus: proposed\npaths: [src/api/**]\n---\n# Draft\n")

    def test_only_applicable_loaded(self):
        adrs = ag.load_adrs(self.root)
        r = ag.applicable_adrs(["src/api/routes.py"], adrs)
        titles = [a["title"] for a in r["selected"]]
        self.assertEqual(titles, ["API versioning"])  # billing + proposed draft not loaded
        self.assertTrue(any(a.endswith("0002-billing.md") for a in r["unrelated_not_loaded"]))

    def test_conflict_with_provenance(self):
        adrs = ag.load_adrs(self.root)
        c = ag.conflicts({"src/api/routes.py": "app.get('/v1_endpoint/x')"}, adrs)
        self.assertEqual(len(c), 1); self.assertIn("0001-api-versioning.md", c[0]["adr"])

    def test_proposal_does_not_rewrite_existing(self):
        before = (self.root / "docs" / "adr" / "0001-api-versioning.md").read_text()
        new = ag.draft_proposal(self.root, "Adopt queue X", ["src/jobs/**"], "context", "use X")
        self.assertTrue((self.root / new).exists())
        self.assertEqual((self.root / "docs" / "adr" / "0001-api-versioning.md").read_text(), before)
        self.assertIn("0004", new)

if __name__ == "__main__": unittest.main()
