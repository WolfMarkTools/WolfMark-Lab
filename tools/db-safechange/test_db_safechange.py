import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from db_safechange import analyze_sql, classify_env, preflight, Acks, redact_url

DEV = "postgres://user:pw@localhost:5432/app_dev"
PROD = "postgres://user:s3cret@db.example.com:5432/app_prod"

class TestDBSafeChange(unittest.TestCase):
    def test_safe_additive_passes(self):
        r = preflight("CREATE INDEX idx ON users(email);", DEV)
        self.assertEqual(r["verdict"], "pass"); self.assertEqual(r["findings"], [])

    def test_destructive_detected(self):
        kinds = [f["kind"] for f in analyze_sql("DROP TABLE users; DELETE FROM sessions;")]
        self.assertIn("drop-table", kinds); self.assertIn("delete-without-where", kinds)
        guarded = analyze_sql("DELETE FROM sessions WHERE expired;")
        self.assertEqual(guarded, [])

    def test_prod_requires_ack(self):
        sql = "ALTER TABLE users ADD COLUMN nickname text;"
        self.assertEqual(preflight(sql, PROD)["verdict"], "ack_required")
        tok = Acks().issue(sql, PROD)
        self.assertEqual(preflight(sql, PROD, ack_token=tok, acks=Acks())["verdict"], "pass")

    def test_shadow_misuse_blocked(self):
        r = preflight("CREATE TABLE t(id int);", DEV, shadow_url=PROD)
        self.assertEqual(r["verdict"], "block")

    def test_credentials_redacted(self):
        r = preflight("CREATE TABLE t(id int);", PROD)
        self.assertNotIn("s3cret", str(r)); self.assertEqual(redact_url(PROD).count("s3cret"), 0)

    def test_env_classification(self):
        self.assertTrue(classify_env(PROD)["prod_like"])
        self.assertFalse(classify_env(DEV)["prod_like"])
        self.assertEqual(classify_env(DEV)["database"], "app_dev")

if __name__ == "__main__": unittest.main()
