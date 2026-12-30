import json
from pathlib import Path
import tempfile
import unittest
from ab_recipe import Recipe, Runtime
from capability import Catalog, forms

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {p.stem: p for p in (ROOT / "examples/v2").glob("*.abr")}


class V2(unittest.TestCase):
    def test_shared(self):
        files = [Recipe(path) for path in SOURCES.values()]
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
        legacy = Recipe(ROOT / "fixtures/legacy-compressor.abr")
        self.assertEqual(len(forms(legacy.data)), 3)
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp) / "plain.abr"
            text = SOURCES["compressor"].read_text()
            plain.write_text(
                text.split("\nui:")[0] + "\nbindings:" + text.split("\nbindings:")[1]
            )
            app = Recipe(plain)
            other = Catalog([app, Recipe(SOURCES["ffmpeg"])])
            self.assertEqual(other.template("compressor", "compress"), plan)
            self.assertEqual(app.context({}), catalog.index["compressor"].context({}))
            self.assertNotIn("segmented", json.dumps(app.context({})))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.abr"
            for name, old, new in json.loads(
                (ROOT / "fixtures/cases.json").read_text()
            ):
                with self.subTest(name=name, change=new):
                    raw = SOURCES[name].read_text()
                    self.assertIn(old, raw)
                    p.write_text(raw.replace(old, new, 1))
                    with self.assertRaises(ValueError):
                        Catalog(
                            [Recipe(p if k == name else v) for k, v in SOURCES.items()]
                        )
            with self.assertRaises(ValueError):
                Catalog(files + files)

    def test_named_results(self):
        catalog = Catalog([Recipe(p) for p in SOURCES.values()])
        node = catalog.template("archive", "start")
        self.assertEqual((node["id"], node["action"]), ("archive", "start"))
        spec = node["spec"]
        self.assertEqual(
            spec["run"]["steps"][1]["args"]["original"], {"step": 0, "field": "output"}
        )
        self.assertEqual(spec["returns"]["compressed"]["from"], ["encode", "output"])
        self.assertEqual(
            spec["returns"]["backup_file"]["from"], ["backup", "duplicate"]
        )
        self.assertEqual(
            node["children"][0]["spec"]["returns"]["output"]["carrier"], "file"
        )

    def test_scope(self):
        audio = Recipe(SOURCES["audio"])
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
            p = Path(tmp) / "loop.abr"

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
                return Recipe(p)

            with self.assertRaises(ValueError):
                Catalog([loop("direct", "direct")])
            with self.assertRaises(ValueError):
                Catalog([loop("first", "second"), loop("second", "first")])
            app = Recipe(SOURCES["compressor"])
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

    def test_yaml_and_size_limit(self):
        browser = SOURCES["browser"].read_text()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.abr"
            for replacement in [
                "id: &unused browser",
                "id: !!str browser",
                "<<: {id: browser}",
            ]:
                p.write_text(browser.replace("id: browser", replacement))
                with self.assertRaises(ValueError):
                    Recipe(p)
            raw = browser.replace("\n", "\r\n").encode()
            p.write_bytes(raw.ljust(65536))
            Recipe(p)
            p.write_bytes(raw.ljust(65537))
            with self.assertRaises(ValueError):
                Recipe(p)

    def test_state_arguments(self):
        from ab_results import sequence_outputs, step_args
        from capability import requirements

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.abr"
            p.write_text(
                SOURCES["compressor"]
                .read_text()
                .replace(
                    "actions:",
                    "state:\n  preset: {type: enum, values: [high, standard], provider: prefs@1, field: quality}\nactions:",
                )
                .replace("{param: quality}", "{state: preset}")
                .replace(
                    "bindings: []",
                    "bindings: [{trigger: {kind: press, key: A}, action: compress}]",
                )
            )
            app = Recipe(p)
            catalog = Catalog([app, Recipe(SOURCES["ffmpeg"])])
            self.assertIn(
                ("read", "prefs@1", "quality"), requirements(app.data, "compress")
            )
            cache = Path(tmp) / "cache"
            app.build(cache)
            runtime = Runtime(cache)
            args = {"source": {"resource": "video", "handle": "input"}}
            valid = {"preset": "high"}
            node, _ = catalog.plan("compressor", "compress", args, valid, True)
            self.assertEqual(step_args(node, 0, args, valid, [])["quality"], "high")
            self.assertEqual(runtime.inputs(valid), {"A": "compress"})
            self.assertNotIn("preset", json.dumps(runtime.context(valid)))
            output = {"output": {"resource": "video", "handle": "done"}}
            self.assertEqual(sequence_outputs(node, [output]), output)
            for state in [{}, {"preset": "compact"}, {"preset": 1}]:
                self.assertEqual(app.activate(state), ({}, {}))
                self.assertEqual(runtime.inputs(state), {})
                self.assertEqual(app.context(state)["actions"], {})
                self.assertEqual(runtime.context(state)["parameters"], {})
                self.assertEqual(forms(app.data, state=state), [])
                with self.assertRaises(ValueError):
                    runtime.plan("compress", state)
                with self.assertRaises(ValueError):
                    catalog.plan("compressor", "compress", args, state)
                with self.assertRaises(ValueError):
                    step_args(node, 0, args, state, [])

    def test_parameter_and_receipt_evidence(self):
        from ab_results import verify_result

        audio = Recipe(SOURCES["audio"])
        node = Catalog([audio]).template("audio", "set_volume")
        args = {"volume": 0}
        self.assertEqual(verify_result(node, args, {"state": {"volume": 0}}, {}), {})
        for value in [False, 1, "0", None]:
            with self.assertRaises(ValueError):
                verify_result(node, args, {"state": {"volume": value}}, {})
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "receipt.abr"
            p.write_text(
                SOURCES["audio"]
                .read_text()
                .replace("field: volume, equals: {param: volume}", "receipt: true")
            )
            node = Catalog([Recipe(p)]).template("audio", "set_volume")
            self.assertEqual(verify_result(node, args, {"receipt": True}, {}), {})
            for invalid in [
                {"receipt": 1},
                {"receipt": False},
                {"state": {"volume": 0}},
            ]:
                with self.assertRaises(ValueError):
                    verify_result(node, args, invalid, {})
