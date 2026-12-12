import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from safe_exec import Policy, DEFAULT_POLICY, classify, redact

class TestSafeExec(unittest.TestCase):
    def test_catastrophic_rm_denied(self):
        d = DEFAULT_POLICY.decide("rm -rf /")
        self.assertEqual(d["decision"], "deny")

    def test_home_expansion_denied(self):
        d = DEFAULT_POLICY.decide("rm -rf $HOME", env={"HOME": "/home/mark"})
        self.assertEqual(d["decision"], "deny"); self.assertIn("/home/mark", d["expanded"])

    def test_chained_command_denied(self):
        d = DEFAULT_POLICY.decide("echo ok && rm -rf /tmp/x")
        self.assertEqual(d["decision"], "deny")

    def test_approval_cannot_override_deny(self):
        tok = DEFAULT_POLICY.issue_token("git reset --hard HEAD")
        # fresh policy with same key: token is valid-scoped, but deny must still win
        p = Policy(DEFAULT_POLICY.rules, key=DEFAULT_POLICY.key)
        d = p.decide("git reset --hard HEAD", token=tok["token"])
        self.assertEqual(d["decision"], "deny")

    def test_ask_token_scoped_and_single_use(self):
        p = Policy([{"name": "ask-db", "classes": ["database-destructive"], "decision": "ask"}], key="k1")
        cmd = "psql -c 'DROP TABLE users'"
        self.assertEqual(p.decide(cmd)["decision"], "ask")
        tok = p.issue_token(cmd)
        self.assertEqual(p.decide(cmd, token=tok["token"])["decision"], "allow")
        self.assertEqual(p.decide(cmd, token=tok["token"])["decision"], "ask")  # reused -> rejected
        tok2 = p.issue_token("psql -c 'TRUNCATE TABLE logs'")
        self.assertEqual(p.decide(cmd, token=tok2["token"])["decision"], "ask")  # wrong fingerprint

    def test_unresolved_expansion_asks(self):
        p = Policy([], key="k2")
        d = p.decide("rm -rf ${SOME_UNSET_VAR}", env={})
        self.assertEqual(d["decision"], "ask")

    def test_redaction(self):
        out = redact("connect password=hunter2 token=abc123", env={"X": "hunter2"})
        self.assertNotIn("hunter2", out); self.assertNotIn("abc123", out)

    def test_harmless_command_runs(self):
        p = Policy([], key="k3")
        r = p.run("echo hello-safe-exec")
        self.assertTrue(r["executed"]); self.assertEqual(r["exit_code"], 0)
        self.assertIn("hello-safe-exec", r["stdout"])

if __name__ == "__main__": unittest.main()
