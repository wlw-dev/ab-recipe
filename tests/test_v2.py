import json
from pathlib import Path
import tempfile
import unittest
from ab_manuscript import Manuscript, Runtime
from capability import Catalog, forms

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {p.stem: p for p in (ROOT / "examples/v2").glob("*.abm")}


class V2(unittest.TestCase):
    def test_shared(self):
        files = [Manuscript(path) for path in SOURCES.values()]
        catalog = Catalog(files)
        self.assertEqual(set(catalog.bridge_plan()), {"org.ab.readline", "org.ab.vim"})
        handle = {"resource": "video", "handle": "h1"}
        for preset in ["high", "standard", "compact", None]:
            params = {"source": handle}
            if preset:
                params["quality"] = preset
            plan, args = catalog.plan("compressor", "compress", params, {}, True)
            self.assertEqual(args["quality"], preset or "standard")
            self.assertEqual(plan["children"][0]["id"], "ffmpeg")
        legacy = Manuscript(ROOT / "fixtures/legacy-compressor.abm")
        self.assertEqual(len(forms(legacy.data)), 3)
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp) / "plain.abm"
            text = SOURCES["compressor"].read_text()
            plain.write_text(
                text.split("\nui:")[0] + "\nbindings:" + text.split("\nbindings:")[1]
            )
            app = Manuscript(plain)
            other = Catalog([app, Manuscript(SOURCES["ffmpeg"])])
            self.assertEqual(other.template("compressor", "compress"), plan)
            self.assertEqual(app.context({}), catalog.index["compressor"].context({}))
            self.assertNotIn("segmented", json.dumps(app.context({})))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.abm"
            for name, old, new in json.loads(
                (ROOT / "fixtures/cases.json").read_text()
            ):
                with self.subTest(name=name, change=new):
                    raw = SOURCES[name].read_text()
                    self.assertIn(old, raw)
                    p.write_text(raw.replace(old, new, 1))
                    with self.assertRaises(ValueError):
                        Catalog(
                            [
                                Manuscript(p if k == name else v)
                                for k, v in SOURCES.items()
                            ]
                        )
            with self.assertRaises(ValueError):
                Catalog(files + files)

    def test_scope(self):
        audio = Manuscript(SOURCES["audio"])
        c = Catalog([audio])
        state = dict(connected=True, volume=0)
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "audio"
            audio.build(cache)
            r = Runtime(cache)
            self.assertEqual(r.context(state)["state"], {"volume": 0})
            self.assertEqual(r.context({"volume": 0})["actions"], {})
            self.assertEqual(list(r.loaded), ["agent"])
            for k in ["provider", "executor", "when", "connected", "bindings"]:
                self.assertNotIn(k, json.dumps(r.context(state)))
        for args in [
            {},
            {"volume": 101},
            {"volume": -1},
            {"volume": True},
            {"volume": "1"},
            {"volume": 1, "debug": True},
        ]:
            with self.assertRaises(ValueError):
                c.plan("audio", "set_volume", args, state, True)
        self.assertEqual(
            c.plan("audio", "set_volume", {"volume": 0}, state, True)[1], {"volume": 0}
        )

    def test_cycles_and_missing_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "loop.abm"

            def loop(name, target):
                p.write_text(f"""---
version: 2
id: {name}
kind: service
revision: 1
bindings: []
actions:
  loop:
    label: 循环
    composable: true
    run:
      type: sequence
      steps:
        - {{target: {target}, revision: 1, action: loop, args: {{}}}}
---
""")
                return Manuscript(p)

            with self.assertRaises(ValueError):
                Catalog([loop("direct", "direct")])
            with self.assertRaises(ValueError):
                Catalog([loop("first", "second"), loop("second", "first")])
            app = Manuscript(SOURCES["compressor"])
            cache = Path(tmp) / "cache"
            app.build(cache)
            runtime = Runtime(cache)
            plan = runtime.installation(
                set(), {"ffmpeg": "ffmpeg", "ffprobe": "ffmpeg"}
            )
            self.assertEqual(plan["packages"], ["ffmpeg"])
            self.assertIsNone(plan["argv"])
            self.assertEqual(set(runtime.loaded), {"launch"})
            with self.assertRaises(ValueError):
                Catalog([app])
