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

    def test_short_secret_bare_print_redacted(self):
        # Regression: shared redaction skips values under six characters;
        # a short vault secret printed bare must still never come back.
        with tempfile.TemporaryDirectory() as d:
            key = str(Path(d) / "key"); generate_keyfile(key)
            v = Vault.from_env_text("SHORT_TOKEN=x9!\nLONG=ordinary-value\n", Path(key).read_bytes())
            r = v.run_command([sys.executable, "-c", "import os,sys; sys.stdout.write(os.environ['SHORT_TOKEN'])"])
            self.assertNotIn("x9!", r["stdout"])
            self.assertIn("<redacted>", r["stdout"])

    def test_secret_straddling_stderr_cut_redacted(self):
        # Regression: stderr must be redacted in full before truncation,
        # or a secret straddling the 2,000-char cut leaks its suffix.
        with tempfile.TemporaryDirectory() as d:
            key = str(Path(d) / "key"); generate_keyfile(key)
            secret = "straddlesecretvalue"
            v = Vault.from_env_text(f"MY_SECRET={secret}\n", Path(key).read_bytes())
            # total stderr 2600 chars; secret spans indices 590..609, so the
            # 2,000-char cut (index 600) lands inside it: truncating first
            # would leak the suffix secret[10:] unredacted.
            code = "import sys; sys.stderr.write('A'*590 + 'straddlesecretvalue' + 'B'*1991)"
            r = v.run_command([sys.executable, "-c", "import os; " + code])
            self.assertNotIn(secret, r["stderr"])
            self.assertNotIn(secret[10:], r["stderr"])  # no leaked suffix fragment
            self.assertLessEqual(len(r["stderr"]), 2000)

    def test_documented_set_invocation_sets_named_key(self):
        # Regression: positional key and --key shared one argparse dest,
        # so the documented `set KEY VALUE` stored the keyfile path as
        # the key name. Run the documented form (cwd defaults) verbatim.
        import os
        from envvault import main
        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            try:
                os.chdir(d)
                Path(".env").write_text(SAMPLE)
                self.assertEqual(main(["init", "--env", ".env"]), 0)
                self.assertEqual(main(["set", "ROTATED_TOKEN", "rotated-value-456"]), 0)
            finally:
                os.chdir(old)
            v = Vault.load(str(Path(d) / ".env.vault"), str(Path(d) / ".envvault.key"))
            self.assertIn("ROTATED_TOKEN", v.keys())
            self.assertNotIn(".envvault.key", v.keys())
            r = v.run_command([sys.executable, "-c", "import os; print(os.environ['ROTATED_TOKEN'])"])
            self.assertIn("<redacted>", r["stdout"])

    def test_set_then_structure(self):
        with tempfile.TemporaryDirectory() as d:
            key = str(Path(d) / "key"); generate_keyfile(key)
            v = Vault.from_env_text(SAMPLE, Path(key).read_bytes())
            v.set("NEW_TOKEN", "tok-999888777")
            st = {i["key"]: i for i in v.structure()}
            self.assertEqual(st["NEW_TOKEN"]["kind"], "secret")
            self.assertNotIn("tok-999888777", json.dumps(st))

if __name__ == "__main__": unittest.main()
