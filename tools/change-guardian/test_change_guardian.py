import subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from change_guardian import ChangeGuardian, OverlapError

def sh(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

class TestChangeGuardian(unittest.TestCase):
    def setUp(self):
        self.repo = Path(tempfile.mkdtemp()); self.state = Path(tempfile.mkdtemp())
        sh(self.repo, "init", "-q"); sh(self.repo, "config", "user.email", "t@t.t"); sh(self.repo, "config", "user.name", "t")
        (self.repo / "a.py").write_text("A=1\n"); (self.repo / "b.py").write_text("B=1\n")
        sh(self.repo, "add", "-A"); sh(self.repo, "commit", "-qm", "base")
        # pre-existing user work: unstaged edit + untracked file, BEFORE baseline
        (self.repo / "b.py").write_text("B=2-user\n")
        (self.repo / "user_notes.txt").write_text("mine\n")
        self.g = ChangeGuardian(self.repo, self.state); self.g.baseline_capture()

    def test_attribution_and_rollback_preserves_user_work(self):
        (self.repo / "a.py").write_text("A=2-agent\n")
        (self.repo / "agent_new.py").write_text("N=1\n")
        ch = self.g.changes_since_baseline()
        self.assertIn("a.py", ch["agent_attributed"]); self.assertIn("agent_new.py", ch["created"])
        self.assertIn("b.py", ch["preexisting_unchanged"])
        self.assertIn("user_notes.txt", ch["preexisting_unchanged"])
        res = self.g.rollback()
        self.assertEqual((self.repo / "a.py").read_text(), "A=1\n")
        self.assertFalse((self.repo / "agent_new.py").exists())
        self.assertEqual((self.repo / "b.py").read_text(), "B=2-user\n")   # user work intact
        self.assertEqual((self.repo / "user_notes.txt").read_text(), "mine\n")

    def test_out_of_scope_detected(self):
        (self.repo / "other.py").write_text("x\n")
        self.assertIn("other.py", self.g.out_of_scope(["a.py", "src/**"]))

    def test_overlap_fails_closed(self):
        (self.repo / "a.py").write_text("A=2-agent\n"); self.g.seal()
        (self.repo / "a.py").write_text("A=3-user-after\n")  # later user edit on agent file
        with self.assertRaises(OverlapError):
            self.g.rollback()
        self.assertEqual((self.repo / "a.py").read_text(), "A=3-user-after\n")  # not overwritten

    def test_deleted_file_restored(self):
        (self.repo / "a.py").unlink(); self.g.seal(); self.g.rollback()
        self.assertEqual((self.repo / "a.py").read_text(), "A=1\n")

if __name__ == "__main__": unittest.main()
