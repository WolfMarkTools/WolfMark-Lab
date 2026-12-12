import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import cold_case as cc

PRECEDENTS = [
    {"id": "P1-revert", "kind": "revert", "artifact": "commit abc123 (revert of def456)",
     "quote": "cache layer OOMed prod; do not reintroduce without disk-backed store",
     "paths": ["src/cache.py"], "symbols": ["RedisCache"], "blocker_check": "path_absent:src/disk_cache.py"},
    {"id": "P2-closed-pr", "kind": "closed-pr", "artifact": "PR #77 review comment",
     "quote": "blocked: xml parser is vulnerable to XXE in this codebase",
     "paths": ["src/parse.py"], "symbols": ["XmlParser"], "blocker_check": "symbol_absent:safe_xml_parser"},
    {"id": "P3-decoy", "kind": "comment", "artifact": "issue #9",
     "quote": "we tried a cache once, unrelated",
     "paths": ["docs/notes.md"], "symbols": ["OtherThing"], "blocker_check": "path_present:docs/notes.md"},
]

class TestColdCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "src").mkdir()
        (self.root / "src" / "cache.py").write_text("class RedisCache:\n    pass\n")
        (self.root / "src" / "parse.py").write_text("class XmlParser:\n    pass\n")
        # P2's blocker is now resolved: a safe parser exists in the tree
        (self.root / "src" / "safe.py").write_text("def safe_xml_parser():\n    pass\n")

    def test_binding_expired_and_decoy(self):
        proposal = {"text": "reintroduce RedisCache and XmlParser fast path",
                    "paths": ["src/cache.py", "src/parse.py"], "symbols": ["RedisCache", "XmlParser"]}
        r = cc.check_proposal(proposal, PRECEDENTS, self.root)
        by = {x["precedent"]: x["classification"] for x in r["results"]}
        self.assertEqual(by["P1-revert"], "still-binding")
        self.assertEqual(by["P2-closed-pr"], "expired")
        self.assertNotIn("P3-decoy", by)  # keyword-only decoy not flagged
        self.assertEqual(r["results"][0]["objection_verbatim"][:4], "cach")
        self.assertEqual(cc.ci_exit(r), 1)  # still-binding without waiver fails CI

    def test_waiver_requires_cited_fact(self):
        root = self.root
        self.assertFalse(cc.validate_waiver("we do it differently now", "", root)["accepted"])
        self.assertFalse(cc.validate_waiver("trust me", "nope.py", root)["accepted"])
        self.assertTrue(cc.validate_waiver("disk-backed store added", "src/safe.py", root)["accepted"])

    def test_expired_only_passes_ci(self):
        proposal = {"paths": ["src/parse.py"], "symbols": ["XmlParser"]}
        r = cc.check_proposal(proposal, PRECEDENTS, self.root)
        self.assertEqual(cc.ci_exit(r), 0)
        self.assertEqual(len(r["reopened"]), 1)

if __name__ == "__main__": unittest.main()
