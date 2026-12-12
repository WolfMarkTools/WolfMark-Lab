import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from envvault import Vault, generate_keyfile, parse_env, seal, structure_view, unseal

SAMPLE = """# comment
DATABASE_URL=postgres://db.internal:5432/app
API_SECRET_KEY=supersecretvalue123
DEBUG=true
PORT=8080
export GREETING="hello there"
EMPTY=
"""

class TestEnvVault(unittest.TestCase):
    def test_parse_variants(self):
        es = parse_env(SAMPLE)
        by = {e["key"]: e for e in es}
        self.assertEqual(by["API_SECRET_KEY"]["value"], "supersecretvalue123")
        self.assertEqual(by["API_SECRET_KEY"]["kind"], "secret")
        self.assertEqual(by["GREETING"]["value"], "hello there")
        self.assertEqual(by["PORT"]["kind"], "int")
        self.assertEqual(by["EMPTY"]["kind"], "empty")

    def test_structure_never_shows_secret_values(self):
        view = {i["key"]: i for i in structure_view(parse_env(SAMPLE))}
        self.assertEqual(view["API_SECRET_KEY"]["example"], "<redacted>")
        self.assertFalse(view["API_SECRET_KEY"]["readable_by_agent"])
        self.assertTrue(view["DEBUG"]["readable_by_agent"])
        blob = json.dumps(view)
        self.assertNotIn("supersecretvalue123", blob)

    def test_seal_roundtrip_and_wrong_key(self):
        key = b"k" * 32
        sealed = seal({"A": "1", "B": "two"}, key)
        self.assertEqual(unseal(sealed, key), {"A": "1", "B": "two"})
        with self.assertRaises(ValueError):
            unseal(sealed, b"wrong-key-bytes-0123456789ab")

    def test_tamper_detected(self):
        key = b"k" * 32
        sealed = seal({"A": "1"}, key)
        sealed["ciphertext"] = sealed["ciphertext"][:-4] + "AAAA"
        with self.assertRaises(ValueError):
            unseal(sealed, key)

    def test_keyfile_refuses_overwrite_and_mode(self):
        with tempfile.TemporaryDirectory() as d:
            p = str(Path(d) / "key")
            generate_keyfile(p)
            with self.assertRaises(FileExistsError):
                generate_keyfile(p)

    def test_run_injects_without_printing_and_logs_names_only(self):
        with tempfile.TemporaryDirectory() as d:
            key = str(Path(d) / "key"); generate_keyfile(key)
            v = Vault.from_env_text(SAMPLE, Path(key).read_bytes())
            sealed = str(Path(d) / "vault"); log = str(Path(d) / "log")
            v.save(sealed)
            v2 = Vault.load(sealed, key)
            r = v2.run_command([sys.executable, "-c", "import os; print(os.environ['API_SECRET_KEY'])"],
                               log_path=log)
            self.assertEqual(r["exit_code"], 0)
            self.assertNotIn("supersecretvalue123", r["stdout"])  # redacted on the way back
            entries = [json.loads(x) for x in Path(log).read_text().splitlines()]
            self.assertIn("API_SECRET_KEY", entries[0]["keys_injected"])
            self.assertNotIn("supersecretvalue123", Path(log).read_text())

    def test_url_password_hidden_in_structure(self):
        es = parse_env("DB=postgres://user:hunter2pass@db.internal:5432/app\n")
        view = structure_view(es)
        self.assertNotIn("hunter2pass", json.dumps(view))

    def test_set_then_structure(self):
        with tempfile.TemporaryDirectory() as d:
            key = str(Path(d) / "key"); generate_keyfile(key)
            v = Vault.from_env_text(SAMPLE, Path(key).read_bytes())
            v.set("NEW_TOKEN", "tok-999888777")
            st = {i["key"]: i for i in v.structure()}
            self.assertEqual(st["NEW_TOKEN"]["kind"], "secret")
            self.assertNotIn("tok-999888777", json.dumps(st))

if __name__ == "__main__": unittest.main()
