import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import repomap

class TestRepoMap(unittest.TestCase):
    def _py(self):
        d = Path(tempfile.mkdtemp()); (d / "src/app").mkdir(parents=True); (d / "tests").mkdir()
        (d / "pyproject.toml").write_text("[build-system]\n")
        (d / "src/app/main.py").write_text("def main(): pass\n")
        (d / "src/app/generated_pb2.py").write_text("# GENERATED -- DO NOT EDIT\n")
        (d / "tests/test_app.py").write_text("def test_x(): pass\n")
        return d
    def _node(self):
        d = Path(tempfile.mkdtemp()); (d / "src").mkdir(parents=True); (d / "dist").mkdir()
        (d / "package.json").write_text(json.dumps({"main": "src/index.js", "scripts": {"build": "node build.js", "test": "node --test"}}))
        (d / "src/index.js").write_text("\n"); (d / "dist/bundle.js").write_text("\n")
        return d

    def test_python_map(self):
        m = repomap.selective_map(self._py())
        self.assertIn("src/app/main.py", m["text"]); self.assertIn("tests/test_app.py", m["text"])
        self.assertIn("generated_pb2", m["text"]); self.assertLess(m["est_tokens"], 200)
    def test_node_map(self):
        m = repomap.selective_map(self._node())
        self.assertIn("src/index.js", m["text"]); self.assertIn("node build.js", m["text"]); self.assertIn("dist/", m["text"])
    def test_cli_json(self):
        import subprocess
        p = subprocess.run([sys.executable, str(Path(__file__).parent / "repomap.py"), str(self._py()), "--json"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0); self.assertIn("selective map", json.loads(p.stdout)["text"])

if __name__ == "__main__": unittest.main()
