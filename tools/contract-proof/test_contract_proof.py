import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import contract_proof as cp

SPEC = {"provider": "example-hooks", "source_url": "https://example.invalid/docs/webhooks",
        "docs_version": "2026-06", "signature_header": "X-Sig", "encoding": "hex",
        "timestamp_header": "X-Timestamp", "tolerance_seconds": 300,
        "sample_payload": {"id": "evt_1"}}

class TestContractProof(unittest.TestCase):
    def test_valid_and_negatives(self):
        gen = cp.generate_cases(SPEC, now=1_700_000_000)
        self.assertEqual(gen["status"], "generated")
        recv = lambda raw, h: cp.receiver(raw, h, "test-secret-do-not-use-in-prod", SPEC, now=1_700_000_000)
        # fresh cases were generated at fixed now inside receiver via closure now; stale case uses old ts
        r = cp.run_cases(gen, recv)
        by = {x["case"]: x["pass"] for x in r["results"]}
        self.assertTrue(by["valid-accept"], r["results"])
        self.assertTrue(by["invalid-signature-reject"])
        self.assertTrue(by["tampered-raw-body-reject"])   # catches raw-body re-serialisation mistakes
        self.assertTrue(by["missing-signature-reject"])
        self.assertTrue(by["stale-replay-reject"])
        self.assertTrue(r["provenance"]["source_url"].startswith("https://"))

    def test_unprovenanced_spec_is_unresolved_not_invented(self):
        gen = cp.generate_cases({"signature_header": "X-Sig"})
        self.assertEqual(gen["status"], "unresolved"); self.assertEqual(gen["cases"], [])

    def test_base64_encoding(self):
        s = cp.sign(b"hello", "k", "base64")
        self.assertTrue(cp.verify(b"hello", s, "k", "base64"))
        self.assertFalse(cp.verify(b"hell0", s, "k", "base64"))

if __name__ == "__main__": unittest.main()
