import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ab_recipe import Recipe

ROOT = Path(__file__).resolve().parents[1]
READY = {"mode": "normal", "filetype": "python", "saved": True, "named": True}
PROMPT = {"mode": "prompt", "line_empty": True}


def load(name):
    layer = ROOT / f"user/{name}.abr"
    return Recipe(ROOT / f"examples/{name}.abr", layer if layer.exists() else None)


class TestRecipe(unittest.TestCase):
    def test_reject_old_suffix(self):
        with TemporaryDirectory() as directory:
            old = Path(directory) / "vim.abm"
            old.write_bytes((ROOT / "examples/vim.abr").read_bytes())
            with self.assertRaisesRegex(ValueError, "abr"):
                Recipe(old)

    def test_layers(self):
        base = Recipe(ROOT / "examples/vim.abr")
        self.assertEqual(base.activate(READY)[0]["A"], "insert")
        vim = load("vim")
        self.assertEqual(vim.activate(READY)[0]["A"], "user.python")
        self.assertEqual(vim.activate(READY)[0]["X"], "insert")
        self.assertNotIn("user.python", vim.context(READY)["actions"])
        self.assertNotIn("shellescape", str(vim.context(READY)))

    def test_modes(self):
        vim = load("vim")
        keys, live = vim.activate(READY)
        self.assertEqual(
            [live[keys[k]]["run"]["key"] for k in ["LEFT", "DOWN", "UP", "RIGHT"]],
            list("hjkl"),
        )
        self.assertEqual(vim.activate({"mode": "insert"})[0], {"B": "normal"})
        for state in [
            {},
            {"mode": "normal"},
            dict(READY, saved=False),
            dict(READY, named=False),
            dict(READY, filetype="text"),
            dict(READY, named=1),
        ]:
            self.assertNotIn("A", vim.activate(state)[0])

    def test_shell(self):
        bash = load("bash")
        self.assertEqual(bash.activate(PROMPT)[0]["A"], "user.monitor")
        self.assertIn("user.monitor", bash.context(PROMPT)["actions"])
        for mode in [
            {},
            {"mode": "prompt"},
            {"mode": "prompt", "line_empty": False},
            {"mode": "running", "line_empty": True},
        ]:
            self.assertNotIn("user.monitor", bash.context(mode)["actions"])
        self.assertEqual(load("top").activate({"mode": "main"})[0], {"B": "quit"})
        self.assertEqual(load("viewer").activate({"can_zoom": True})[0], {"A": "zoom"})
        self.assertIn(
            "read", load("cat").context({"selection": "readable_text"})["actions"]
        )

    def test_invalid(self):
        source = (ROOT / "user/bash.abr").read_text()
        cases = [
            source.replace("key: A", f"key: {key}")
            for key in ("LB", "RB", "LT", "RT", "START", "SELECT")
        ]
        cases.extend(
            [
                source.replace("kind: press", "kind: chord"),
                source.replace("extends: bash", "extends: vim"),
                source.replace("action: user.monitor", "action: other"),
                source.replace("version: 1", "version: 1\nversion: 1"),
                source.replace("shell.line", "unknown"),
            ]
        )
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "layer.abr"
            for case in cases:
                with self.subTest(case=case):
                    path.write_text(case)
                    with self.assertRaises(ValueError):
                        Recipe(ROOT / "examples/bash.abr", path)


if __name__ == "__main__":
    unittest.main()
