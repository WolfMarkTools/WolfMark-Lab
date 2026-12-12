import json, sqlite3, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from safesample import scrub, proof_note

def make_db(path):
    con = sqlite3.connect(path)
    con.executescript("""
    CREATE TABLE users (id INTEGER PRIMARY KEY, full_name TEXT, email TEXT, phone TEXT, api_token TEXT, notes TEXT);
    CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), total REAL, card_number TEXT);
    """)
    con.executemany("INSERT INTO users VALUES (?,?,?,?,?,?)", [
        (1, "Ada Realperson", "ada@realmail.example", "+44 7700 900123", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signaturepart", "ordinary meeting note"),
        (2, "Bob Realperson", "bob@realmail.example", "+44 7700 900456", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIyIn0.signaturepart", "another ordinary note"),
    ])
    con.executemany("INSERT INTO orders VALUES (?,?,?,?)", [
        (10, 1, 42.5, "4111 1111 1111 1111"),
        (11, 2, 9.99, "5500 0055 5555 5559"),
    ])
    con.commit(); con.close()

class TestSafeSample(unittest.TestCase):
    def test_scrub_masks_and_joins_survive(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = str(Path(d) / "prod.db"), str(Path(d) / "sample.db")
            make_db(src)
            m = scrub(src, out)
            con = sqlite3.connect(out)
            emails = [r[0] for r in con.execute("SELECT email FROM users ORDER BY id")]
            self.assertTrue(all(e.endswith("@example.invalid") for e in emails))
            self.assertEqual(len(set(emails)), 2)
            joined = con.execute("SELECT COUNT(*) FROM orders o JOIN users u ON u.id=o.user_id").fetchone()[0]
            self.assertEqual(joined, 2)  # FK relabelling consistent
            cards = [r[0] for r in con.execute("SELECT card_number FROM orders ORDER BY id")]
            self.assertTrue(all(len(c.replace("-", "")) == 16 for c in cards))
            self.assertNotIn("4111", cards[0])
            # original untouched
            con.close()
            orig = sqlite3.connect(src)
            self.assertEqual(orig.execute("SELECT email FROM users WHERE id=1").fetchone()[0], "ada@realmail.example")

    def test_manifest_and_proof_note(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = str(Path(d) / "p.db"), str(Path(d) / "s.db")
            make_db(src)
            m = scrub(src, out)
            self.assertIn("users.email", m["masked_columns"])
            self.assertIn("users.api_token", m["masked_columns"])
            self.assertEqual(m["verification"]["findings"], [])
            self.assertIn("users.notes", m["verification"]["unverified_columns"])
            note = proof_note(m)
            self.assertIn("NOT certified PII-free", note)
            self.assertNotIn("ada@realmail.example", json.dumps(m))

    def test_deterministic_per_seed(self):
        with tempfile.TemporaryDirectory() as d:
            src = str(Path(d) / "p.db"); make_db(src)
            a, b = str(Path(d) / "a.db"), str(Path(d) / "b.db")
            scrub(src, a); scrub(src, b)
            ea = sorted(r[0] for r in sqlite3.connect(a).execute("SELECT email FROM users"))
            eb = sorted(r[0] for r in sqlite3.connect(b).execute("SELECT email FROM users"))
            self.assertEqual(ea, eb)

    def test_refuses_in_place(self):
        with tempfile.TemporaryDirectory() as d:
            src = str(Path(d) / "p.db"); make_db(src)
            with self.assertRaises(ValueError):
                scrub(src, src)

    def test_keep_column(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = str(Path(d) / "p.db"), str(Path(d) / "s.db")
            make_db(src)
            m = scrub(src, out, keep={"users.notes"})
            self.assertIn("users.notes", m["keep_columns"])
            self.assertNotIn("users.notes", m["masked_columns"])

if __name__ == "__main__": unittest.main()
