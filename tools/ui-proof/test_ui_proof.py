import http.server, sys, threading, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import ui_proof as up

PAGE = "<html><body><h1>Checkout</h1><button>Pay now</button></body></html>"

class TestUIProof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(s):
                b = PAGE.encode(); s.send_response(200); s.send_header("Content-Type", "text/html")
                s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
            def log_message(s, *a): pass
        cls.srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}/"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()

    def test_visible_needs_dom_plus_screenshot(self):
        dom = up.fetch_dom_text(self.url); self.assertIn("Pay now", dom)
        j = {"name": "checkout", "criteria": [{"kind": "visible", "text": "Pay now"}]}
        ok = up.evaluate(j, {"dom_text": dom, "screenshot_taken": True, "console_errors": []})
        self.assertTrue(ok["pass"])
        no_shot = up.evaluate(j, {"dom_text": dom, "screenshot_taken": False, "console_errors": []})
        self.assertFalse(no_shot["pass"])

    def test_screenshot_alone_cannot_prove_interaction(self):
        j = {"name": "pay", "criteria": [{"kind": "interaction", "text": "Pay now"}]}
        r = up.evaluate(j, {"dom_text": "Pay now", "screenshot_taken": True, "interacted": False})
        self.assertFalse(r["pass"]); self.assertIn("screenshot alone", r["results"][0]["reasons"][0])
        r2 = up.evaluate(j, {"dom_text": "Pay now", "screenshot_taken": True, "interacted": True})
        self.assertTrue(r2["pass"])

    def test_console_and_network_fail_proof(self):
        j = {"name": "x", "criteria": [{"kind": "console-clean"}, {"kind": "network-ok", "network": "/api/pay"}]}
        r = up.evaluate(j, {"dom_text": "", "screenshot_taken": True, "interacted": True,
                            "console_errors": ["TypeError"], "failed_requests": ["/api/pay 500"]})
        self.assertFalse(r["pass"])

    def test_viewports(self):
        j = {"name": "v", "criteria": [{"kind": "visible", "text": "Checkout"}]}
        obs = {"dom_text": "Checkout", "screenshot_taken": True, "console_errors": []}
        out = up.evaluate_viewports(j, {"desktop": obs, "mobile": obs})
        self.assertTrue(out["desktop"]["pass"] and out["mobile"]["pass"])

if __name__ == "__main__": unittest.main()
