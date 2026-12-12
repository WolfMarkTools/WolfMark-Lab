import json, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import release_captain as rc

def sh(repo, *a): subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)

class TestReleaseCaptain(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        sh(self.repo, "init", "-q"); sh(self.repo, "config", "user.email", "t@t.t"); sh(self.repo, "config", "user.name", "t")
        (self.repo / "package.json").write_text(json.dumps({"name": "x", "version": "1.2.3", "files": ["index.js", ".env"]}))
        (self.repo / "index.js").write_text("module.exports=1\n")
        (self.repo / "CHANGELOG.md").write_text("# Changelog\n\n## [1.2.2]\n- old\n")
        (self.repo / "LICENSE").write_text("MIT\n")
        (self.repo / ".env").write_text("SECRET=1\n")
        sh(self.repo, "add", "-A"); sh(self.repo, "commit", "-qm", "base")

    def test_mismatch_and_secret_block(self):
        p = rc.build_packet(self.repo)
        kinds = [f["kind"] for f in p["findings"]]
        self.assertIn("version-changelog-mismatch", kinds)
        self.assertEqual(p["readiness"], "blocked")
        self.assertTrue(p["stops_before_publish"])
        self.assertIn("NONE", p["publish_action"])

    def test_clean_aligned_passes(self):
        (self.repo / "CHANGELOG.md").write_text("# Changelog\n\n## [1.2.3]\n- new\n")
        (self.repo / ".env").unlink()
        (self.repo / "package.json").write_text(json.dumps({"name": "x", "version": "1.2.3", "files": ["index.js"]}))
        sh(self.repo, "add", "-A"); sh(self.repo, "commit", "-qm", "fix")
        p = rc.build_packet(self.repo, evidence={"status": "pass"})
        self.assertEqual(p["readiness"], "ready-for-approval")
        self.assertEqual(p["evidence"]["status"], "pass")

    def test_no_evidence_is_unproven(self):
        p = rc.build_packet(self.repo)
        self.assertEqual(p["evidence"]["status"], "unproven")

if __name__ == "__main__": unittest.main()
