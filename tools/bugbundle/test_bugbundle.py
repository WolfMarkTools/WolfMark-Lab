import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from bugbundle import build_bundle, render_markdown, sanitize_url

CAP = {
    "reporter_text": "Checkout button does nothing on mobile",
    "url": "https://shop.example/checkout?token=supersecret123&step=2",
    "timestamp": "2026-12-12T10:00:00Z",
    "user_agent": "Mozilla/5.0 Test",
    "viewport": {"width": 390, "height": 844},
    "element": {"path": "body > form > button#pay", "text": "Pay now"},
    "steps": ["Open checkout on mobile", "Tap Pay now"],
    "console": [
        {"level": "info", "text": "boot ok"},
        {"level": "error", "text": "TypeError: token=abc123secret is not a function"},
        {"level": "error", "text": "second failure"},
    ],
    "network": [
        {"method": "GET", "url": "https://shop.example/app.js", "status": 200},
        {"method": "POST", "url": "https://shop.example/api/pay?session=xyz789", "status": 500},
    ],
}

class TestBugBundle(unittest.TestCase):
    def test_markdown_sections_and_redaction(self):
        md = render_markdown(CAP)
        self.assertIn("Checkout button does nothing", md)
        self.assertIn("1. Open checkout on mobile", md)
        self.assertIn("button#pay", md)
        self.assertIn("TypeError", md)
        self.assertNotIn("supersecret123", md)
        self.assertNotIn("xyz789", md)
        self.assertNotIn("abc123secret", md)
        self.assertNotIn("boot ok", md)  # info level not listed as errors

    def test_failed_requests_only(self):
        md = render_markdown(CAP)
        self.assertIn("POST https://shop.example/api/pay", md)
        self.assertNotIn("app.js", md)

    def test_sanitize_url(self):
        self.assertNotIn("supersecret123", sanitize_url(CAP["url"]))
        self.assertIn("step=2", sanitize_url(CAP["url"]))

    def test_build_bundle_files_and_screenshot(self):
        with tempfile.TemporaryDirectory() as d:
            shot = Path(d) / "shot.png"; shot.write_bytes(b"\x89PNG fake")
            out = str(Path(d) / "bundle")
            s = build_bundle(CAP, out, screenshot=str(shot))
            self.assertEqual(s["console_errors"], 2)
            self.assertEqual(s["failed_requests"], 1)
            self.assertTrue((Path(out) / "bundle.md").exists())
            self.assertTrue((Path(out) / "screenshot.png").exists())
            data = json.loads((Path(out) / "bundle.json").read_text())
            self.assertNotIn("supersecret123", json.dumps(data))
            self.assertNotIn("xyz789", json.dumps(data))  # network URL params scrubbed too

    def test_missing_screenshot_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):
                build_bundle(CAP, str(Path(d) / "b"), screenshot=str(Path(d) / "nope.png"))

    def test_bearer_credential_fully_redacted(self):
        # Regression (P1): shared redactor consumed only "Bearer", leaving
        # the credential after the scheme visible in both artifacts.
        cap = dict(CAP)
        cap["console"] = [{"level": "error", "text": "Authorization: Bearer abc123SensitiveCredential rejected"}]
        md = render_markdown(cap)
        self.assertNotIn("abc123SensitiveCredential", md)
        self.assertIn("Authorization", md)
        with tempfile.TemporaryDirectory() as d:
            out = str(Path(d) / "b")
            build_bundle(cap, out)
            self.assertNotIn("abc123SensitiveCredential", Path(out, "bundle.json").read_text())

    def test_unknown_status_not_failed(self):
        # Regression (P2): zero-size resource timings are privacy masking
        # on successful cross-origin loads, not failures.
        cap = dict(CAP)
        cap["network"] = [{"method": "GET", "url": "https://cdn.example/app.js", "status": "unknown"},
                          {"method": "GET", "url": "https://cdn.example/legacy.js", "status": 0},
                          {"method": "POST", "url": "https://shop.example/api/pay", "status": 500}]
        md = render_markdown(cap)
        self.assertNotIn("cdn.example", md)
        self.assertIn("api/pay", md)
        with tempfile.TemporaryDirectory() as d:
            s = build_bundle(cap, str(Path(d) / "b"))
            self.assertEqual(s["failed_requests"], 1)

    def test_capture_snippet_listeners(self):
        # Regression (P2): uncaught errors/rejections bypass console.error.
        js = (Path(__file__).parent / "capture.js").read_text()
        self.assertIn('addEventListener("error"', js)
        self.assertIn('addEventListener("unhandledrejection"', js)
        self.assertIn('status: "unknown"', js)
        self.assertNotIn("status: 0", js)

    def test_minimal_capture(self):
        md = render_markdown({})
        self.assertIn("Not provided", md)
        self.assertIn("None captured", md)

if __name__ == "__main__": unittest.main()
