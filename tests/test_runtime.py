import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from ab_manuscript import Manuscript, Runtime

ROOT = Path(__file__).resolve().parents[1]
READY = {"mode": "normal", "saved": True, "filetype": "python", "named": True}


class TestRuntime(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name) / "vim"
        self.manuscript = Manuscript(ROOT / "examples/vim.abm", ROOT / "user/vim.abm")
        self.manuscript.build(self.cache)

    def test_agent_only(self):
        for section in self.cache.glob("*.json"):
            if section.stem != "agent":
                section.unlink()
        runtime = Runtime(self.cache)
        ctx = runtime.context(READY)
        self.assertEqual(ctx, self.manuscript.context(READY))
        self.assertEqual(ctx["actions"], {"save": "保存"})
        self.assertEqual(ctx["state"], {"mode": "normal"})
        self.assertEqual(set(runtime.loaded), {"agent"})
        self.assertNotIn("write", json.dumps(ctx))
        self.assertNotIn("python", json.dumps(ctx))
        self.assertEqual(runtime.context({"mode": "insert"})["actions"], {})

    def test_layer(self):
        runtime = Runtime(self.cache)
        keys = runtime.inputs(READY)
        self.assertEqual(keys["A"], "user.python")
        self.assertEqual(keys["fn:A"], "save")
        self.assertEqual(keys["radial:N"], keys["fn:A"])
        self.assertEqual(set(runtime.loaded), {"input"})
        self.assertNotIn("fn:A", runtime.inputs({"mode": "insert"}))
        self.assertEqual(runtime.plan(keys["fn:A"], READY)["text"], "write")
        with self.assertRaises(ValueError):
            runtime.plan(keys["A"], dict(READY, saved=False))
        self.assertEqual(set(runtime.loaded), {"input", "run"})

    def test_dependencies(self):
        top = self.cache.parent / "top"
        Manuscript(ROOT / "examples/top.abm").build(top)
        runtime = Runtime(top)
        self.assertEqual(runtime.installation(set(), {})["unresolved"], ["top"])
        plan = runtime.installation(set(), {"top": "procps"})
        self.assertEqual(plan["packages"], ["procps"])
        self.assertIsNone(plan["argv"])
        self.assertEqual(runtime.installation({"top"}, {})["argv"], ["top"])
        self.assertEqual(set(runtime.loaded), {"launch"})

    def test_reserved(self):
        source = (ROOT / "examples/vim.abm").read_text()
        for change in [
            "key: RT",
            "key: START",
            "layer: base, key: A",
            "key: A, key: B",
        ]:
            path = self.cache.parent / "bad.abm"
            path.write_text(source.replace("key: A", change, 1))
            with self.assertRaises(ValueError):
                Manuscript(path)
