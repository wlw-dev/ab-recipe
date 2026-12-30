"""只使用本仓输入。宿主状态、能力和证据均为模拟数据。"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ab_recipe import Recipe, Runtime
from ab_results import sequence_outputs, step_args, verify_result
from capability import Catalog, check_bridges, forms, project_state, requirements

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples/v2"


def vectors(name):
    return json.loads((ROOT / f"fixtures/compat/{name}.json").read_text())


def source(name):
    return Recipe(EXAMPLES / f"{name}.abr")


class Vim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = vectors("vim")
        path = EXAMPLES / "vim.abr"
        old, new = cls.cases["versions"]
        with TemporaryDirectory() as tmp:
            other = Path(tmp) / "vim.abr"
            other.write_text(
                path.read_text()
                .replace(f"revision: {old['revision']}", f"revision: {new['revision']}")
                .replace(old["bridge"], new["bridge"])
            )
            cls.apps = [Recipe(path), Recipe(other)]

    def test_versions_and_conditions(self):
        for app, version in zip(self.apps, self.cases["versions"]):
            self.assertEqual(app.source_digest, version["sha256"])
            self.assertEqual(app.data["revision"], version["revision"])
            component = dict(self.cases["component"], version=version["bridge"])
            self.assertEqual(app.data["bridges"], [component])
            for trigger, name in self.cases["bindings"].items():
                self.assertEqual(app.keys[trigger], name)
            for name, expected in self.cases["actions"].items():
                spec = app.actions[name]
                self.assertEqual(spec["when"], expected["when"])
                self.assertEqual(spec.get("verify"), expected["verify"])
                self.assertEqual(
                    requirements(app.data, name),
                    {("call", "ab.bridge@1", expected["method"])}
                    | {("read", "ab.bridge@1", k) for k in expected["when"]},
                )
            catalog = Catalog([app])
            for case in self.cases["availability"]:
                with self.subTest(version=version, sample=case["sample"]):
                    state = project_state(app.data, {"ab.bridge@1": case["sample"]})
                    keys, available = app.activate(state)
                    self.assertEqual(sorted(available), case["manual"])
                    self.assertEqual(
                        keys, {k: v for k, v in app.keys.items() if v in available}
                    )
                    remote = app.available_actions(
                        state, keep=lambda name: name in ("insert", "normal")
                    )
                    self.assertEqual(
                        remote,
                        [
                            {
                                "id": name,
                                "label": app.actions[name]["label"],
                                "parameters": {},
                            }
                            for name in case["remote_manual"]
                        ],
                    )
                    self.assertEqual(
                        [a["id"] for a in app.available_actions(state, agent=True)],
                        case["agent"],
                    )
                    ctx = app.context(state)
                    self.assertEqual(
                        ctx,
                        {
                            "app": "vim",
                            "manual": app.manual,
                            "summary": app.data["summary"],
                            "state": case["public_state"],
                            "parameters": {},
                            "actions": {
                                k: app.actions[k]["label"] for k in case["agent"]
                            },
                        },
                    )
                    for agent, allowed in [
                        (False, case["manual"]),
                        (True, case["agent"]),
                    ]:
                        for name in app.actions:
                            if name in allowed:
                                catalog.plan("vim", name, {}, state, agent)
                            else:
                                with self.assertRaises(ValueError):
                                    catalog.plan("vim", name, {}, state, agent)

    def test_evidence(self):
        for app in self.apps:
            c = Catalog([app])
            for case in self.cases["verification"]:
                node = c.template(app.id, case["action"])
                if case["verified"]:
                    self.assertEqual(verify_result(node, {}, case["evidence"], {}), {})
                else:
                    with self.assertRaises(ValueError):
                        verify_result(node, {}, case["evidence"], {})

    def test_component_and_connection(self):
        for app, other in (self.apps, self.apps[::-1]):
            component = app.data["bridges"][0]
            options = {
                "missing": None,
                "exact": component,
                "other_version": other.data["bridges"][0],
                "other_protocol": dict(component, protocol="ab.bridge@2"),
                "missing_method": dict(component, capabilities=["state.get"]),
            }
            for case in self.cases["preflight"]:
                installed = options[case["component"]]
                if installed != component:
                    with self.assertRaises(ValueError):
                        check_bridges(app.data, {component["id"]: installed})
                    self.assertEqual(case["remote_manual"], [])
                    continue
                check_bridges(app.data, {component["id"]: installed})
                live = case["live"]

                def keep(name):
                    return name in ("insert", "normal") and all(
                        ("state.get" if kind == "read" else method) in live
                        for kind, _, method in requirements(app.data, name)
                    )

                state = {"mode": "normal", "modified": True}
                self.assertEqual(
                    sorted(app.activate(state, keep=keep)[1]), case["remote_manual"]
                )
                self.assertEqual(
                    sorted(app.context(state, keep=keep)["actions"]),
                    case["remote_manual"],
                )
        # 两个不同的定义引用同一个组件的两个精确版本。
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "alt.abr"
            path.write_text(
                (EXAMPLES / "vim.abr").read_text().replace("id: vim", "id: alt")
            )
            with self.assertRaisesRegex(ValueError, "版本冲突"):
                Catalog([Recipe(path), self.apps[1]]).bridge_plan()


class Browser(unittest.TestCase):
    def test_native_association(self):
        app = source("browser")
        cases = vectors("browser")
        self.assertEqual(app.source_digest, cases["sha256"])
        self.assertEqual(app.data["revision"], cases["revision"])
        self.assertIsNone(app.launch)
        self.assertNotIn("bridges", app.data)
        self.assertEqual(
            app.actions[cases["action"]]["implements"], cases["implements"]
        )
        catalog = Catalog([app, source("audio"), source("copy")])
        links = {"exact": (app.id, app.source_digest), "stale": (app.id, "0" * 64)}
        self.assertIsNone(catalog.native_recipe([links["exact"], None]))
        for name in ["audio", "copy"]:
            self.assertIsNone(
                catalog.native_recipe([(name, catalog.index[name].source_digest)])
            )
        # 同名但不同节点、来源或入口的报告不能混用。
        directory = {tuple(e["key"]): e for e in cases["entries"]}
        self.assertEqual(len(directory), len(cases["entries"]))
        for key, entry in directory.items():
            with self.subTest(key=key):
                linked = catalog.native_recipe(links[k] for k in entry["links"])
                self.assertIn("launch", entry["native"])
                if linked is None:
                    self.assertEqual((entry["manual"], entry["agent"]), ([], []))
                    continue
                supported = set()
                if "open_url" in entry["native"]:
                    supported.add(("call", "example.web@1", "open_url"))
                if "tabs" in entry["native"]:
                    supported.update(
                        {
                            ("read", "example.tabs@1", "muted"),
                            ("call", "example.tabs@1", "mute"),
                        }
                    )

                def keep(name):
                    return requirements(linked.data, name) <= supported

                state = project_state(
                    linked.data, {"example.tabs@1": entry.get("sample", {})}
                )
                form = forms(linked.data, state=state, keep=keep)
                self.assertEqual(sorted(row["action"] for row in form), entry["manual"])
                ctx = linked.context(state, keep=keep)
                self.assertEqual(ctx["state"], {})
                self.assertEqual(sorted(ctx["actions"]), entry["agent"])
                self.assertEqual(sorted(ctx["parameters"]), entry["agent"])
                if entry["agent"]:
                    self.assertEqual(
                        linked.available_actions(state, agent=True, keep=keep),
                        [
                            {
                                "id": "open_url",
                                "label": "打开网址",
                                "implements": cases["implements"],
                                "parameters": ctx["parameters"]["open_url"],
                            }
                        ],
                    )
                    node, args = catalog.plan(
                        linked.id,
                        "open_url",
                        cases["args"],
                        state,
                        True,
                        allow=lambda recipe, name: keep(name),
                    )
                    self.assertEqual(args, cases["args"])
                    with self.assertRaises(ValueError):
                        verify_result(node, args, {"receipt": True}, {})
                else:
                    with self.assertRaises(ValueError):
                        catalog.plan(
                            linked.id,
                            "open_url",
                            cases["args"],
                            state,
                            True,
                            allow=lambda recipe, name: keep(name),
                        )
        for args in [
            {},
            {"url": True},
            {"url": "x\ny"},
            {"url": "网" * 1366},
            {"url": "x", "package": "y"},
        ]:
            with self.assertRaises(ValueError):
                catalog.plan(app.id, "open_url", args, {})


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = vectors("pipeline")
        cls.items = [source(s["source"]) for s in cls.cases["sources"]]
        cls.catalog = Catalog(cls.items)

    def test_dependencies(self):
        app = self.items[0]
        for item, s in zip(self.items, self.cases["sources"]):
            self.assertEqual(
                (item.id, item.data["revision"], item.source_digest),
                (s["id"], s["revision"], s["sha256"]),
            )
        self.assertEqual(app.launch["requires"], self.cases["requires"])
        self.assertEqual(
            [f["parameter"] for f in forms(app.data)[0]["fields"]], self.cases["fields"]
        )
        with TemporaryDirectory() as tmp:
            cache = Path(tmp) / "archive"
            app.build(cache)
            runtime = Runtime(cache)
            report = runtime.installation({"cp", "ffmpeg"}, {"ffprobe": "media"})
            self.assertEqual(report["unresolved"], ["stat"])
            self.assertEqual(report["packages"], ["media"])
            self.assertIsNone(report["argv"])
            self.assertEqual(
                runtime.installation(set(self.cases["requires"]), {})["packages"], []
            )
        for missing in self.cases["reject_without"]:
            with (
                self.subTest(missing=missing),
                self.assertRaisesRegex(ValueError, "未开放"),
            ):
                self.catalog.plan(
                    "archive",
                    "start",
                    self.cases["args"],
                    {},
                    allow=lambda recipe, name: (
                        tuple(missing) not in requirements(recipe.data, name)
                    ),
                )
        self.assertFalse(self.cases["agent"])
        with self.assertRaises(ValueError):
            self.catalog.plan("archive", "start", self.cases["args"], {}, True)
        for args in [
            {},
            {"source": "/tmp/input.mov"},
            {"source": {"resource": "file", "handle": "h"}},
        ]:
            with self.assertRaises(ValueError):
                self.catalog.plan("archive", "start", args, {})

    def test_two_nodes(self):
        # 相同模板，资源池只在当前节点的本次演练有效。
        for node in ("desktop", "server"):
            local = json.loads(
                json.dumps(self.cases),
                object_hook=lambda d: (
                    dict(d, handle=node + "." + d["handle"]) if "handle" in d else d
                ),
            )
            root, args = self.catalog.plan(
                "archive", local["action"], local["args"], {}
            )
            results = []

            def issue(i, field, value):
                if (i, field, value) != (
                    0,
                    "output",
                    {"resource": "video", "handle": node + ".encoded"},
                ):
                    raise ValueError("文件来源不匹配")
                return {"resource": "file", "handle": node + ".view"}

            foreign = "desktop" if node == "server" else "server"
            with self.assertRaisesRegex(ValueError, "来源不匹配"):
                step_args(
                    root,
                    1,
                    args,
                    {},
                    [{"output": {"resource": "video", "handle": foreign + ".encoded"}}],
                    file_view=issue,
                )
            for i, case in enumerate(local["steps"]):
                step = root["children"][i]
                self.assertEqual(root["spec"]["run"]["steps"][i]["id"], case["id"])
                self.assertEqual(
                    (step["id"], step["action"]), (case["target"], case["action"])
                )
                actual = step_args(root, i, args, {}, results, file_view=issue)
                self.assertEqual(actual, case["args"])
                suffix = step["spec"]["run"]["output"]["suffix"]
                self.assertEqual(suffix["map"][actual[suffix["param"]]], case["suffix"])
                results.append(
                    verify_result(step, actual, case["evidence"], case["outputs"])
                )
            self.assertEqual(sequence_outputs(root, results), local["outputs"])

    def test_stop_on_failure(self):
        root, args = self.catalog.plan("archive", "start", self.cases["args"], {})
        steps = self.cases["steps"]
        for bad in self.cases["invalid_evidence"]:
            i = bad["step"]
            with self.assertRaises(ValueError):
                verify_result(
                    root["children"][i],
                    steps[i]["args"],
                    bad["evidence"],
                    steps[i]["outputs"],
                )
        for value in [
            False,
            True,
            0,
            0.5,
            "+1",
            "01",
            "1x",
            "1.0",
            "9223372036854775808",
        ]:
            with self.assertRaises(ValueError):
                verify_result(
                    root["children"][1],
                    steps[1]["args"],
                    {"probe": {"bytes": value}, "same_bytes": True},
                    steps[1]["outputs"],
                )
        for prior in [[], [steps[0]["outputs"]], [steps[1]["outputs"]], [{}]]:
            with self.assertRaises(ValueError):
                step_args(root, 1, args, {}, prior)
            with self.assertRaises(ValueError):
                sequence_outputs(root, prior)
        with self.assertRaises(ValueError):
            step_args(
                root,
                1,
                args,
                {},
                [steps[0]["outputs"]],
                file_view=lambda *_: "/tmp/output",
            )
        with self.assertRaises(ValueError):
            sequence_outputs(
                root, [steps[0]["outputs"], dict(steps[1]["outputs"], extra=True)]
            )
