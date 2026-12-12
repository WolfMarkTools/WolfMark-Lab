import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from wolfmark_core import redact, sha_fingerprint, timed_token, verify_timed_token, plain_token, verify_plain_token

class TestSharedCore(unittest.TestCase):
    def test_redact(self):
        self.assertNotIn("hunter2", redact("password=hunter2 token=abc123", {"X": "hunter2"}))
    def test_fingerprint_stable_and_scoped(self):
        self.assertEqual(sha_fingerprint("rm -rf /"), sha_fingerprint("rm -rf /"))
        self.assertNotEqual(sha_fingerprint("a"), sha_fingerprint("b"))
    def test_timed_token(self):
        t = timed_token("k", "cmd", 2000)
        self.assertTrue(verify_timed_token("k", t, "cmd", now=1000))
        self.assertFalse(verify_timed_token("k", t, "other", now=1000))
        self.assertFalse(verify_timed_token("k", t, "cmd", now=3000))
        self.assertFalse(verify_timed_token("wrong", t, "cmd", now=1000))
    def test_plain_token(self):
        t = plain_token("k", "sql")
        self.assertTrue(verify_plain_token("k", t, "sql"))
        self.assertFalse(verify_plain_token("k", t, "other"))

if __name__ == "__main__": unittest.main()
