import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import upgrade_pilot as up

V1 = "function render(h,o){return h}\nfunction renderLegacy(x){return x}\nmodule.exports = { render, renderLegacy, VERSION: 1 };\n"
V2 = "function renderHtml(h,o){return h}\nmodule.exports = { renderHtml, VERSION: 2 };\n"
CL = "# changelog\n## 2.0.0\n### BREAKING CHANGES\n- rename render to renderHtml\n- renderLegacy removed\n- opts.escape now defaults to false\n"

class TestUpgradePilot(unittest.TestCase):
    def _lib(self, code, changelog=None):
        d = Path(tempfile.mkdtemp()); (d / "index.js").write_text(code)
        (d / "package.json").write_text("{}")
        if changelog: (d / "CHANGELOG.md").write_text(changelog)
        return d
    def _app(self):
        d = Path(tempfile.mkdtemp()); (d / "src").mkdir()
        (d / "src/app.js").write_text("const lib=require('x');\nlib.render('a',{});\nlib.renderLegacy('b');\n")
        return d / "src"

    def test_breaking_packet(self):
        p = up.build_packet(self._lib(V1), self._lib(V2, CL), self._app(), old_version="1.0.0", new_version="2.0.0")
        self.assertTrue(p["breaking_identified"])
        self.assertEqual(p["changelog_parsed"]["renames"], [["render", "renderHtml"]])
        self.assertIn("renderLegacy", p["changelog_parsed"]["removed"])
        self.assertEqual(p["changelog_parsed"]["default_changes"], [["opts.escape", "false"]])
        self.assertTrue(any(u["symbol"] == "render" for u in p["affected_call_sites"]))
        self.assertEqual(p["evidence"]["status"], "unproven")
    def test_patch_no_false_alarm(self):
        p = up.build_packet(self._lib(V1), self._lib(V1.replace("VERSION: 1", "VERSION: 101")), self._app())
        self.assertFalse(p["breaking_identified"]); self.assertEqual(p["affected_call_sites"], [])
    def test_markdown(self):
        p = up.build_packet(self._lib(V1), self._lib(V2, CL), self._app(), old_version="1", new_version="2")
        self.assertIn("Upgrade packet 1 -> 2", up.render_markdown(p))

if __name__ == "__main__": unittest.main()
