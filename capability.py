"""v2 描述导入与纯计划。无设备发现、执行器或模型依赖。"""

from ab_values import choices, accepts, ident, integer, line, normalize, require


def shape(obj, keys):
    require(type(obj) is dict and obj.keys() <= set(keys.split()), "未知字段或应为映射")


def protocol(v):
    if type(v) is not str:
        return False
    name, _, rev = v.partition("@")
    return (
        ident(name)
        and rev.isascii()
        and rev.isdigit()
        and 1 <= len(rev) <= 10
        and rev[0] != "0"
        and int(rev) < 2**32
    )


def revision(v):
    return integer(v) and 0 < v < 2**32


def types(fields, role):
    require(type(fields) is dict, "字段表无效")
    for name, t in fields.items():
        require(ident(name) and type(t) is dict, "字段无效")
        kind = t.get("type")
        attrs = {
            "integer": "min max",
            "boolean": "",
            "string": "",
            "enum": "values",
            "resource": "resource",
        }
        require(kind in attrs and (role != "state" or kind != "resource"), "类型无效")
        shape(
            t,
            "type label "
            + attrs[kind]
            + " "
            + {
                "state": "agent provider field",
                "param": "default required",
                "return": "",
            }[role],
        )
        require("label" not in t or line(t["label"]), "名称无效")
        if role == "state":
            require(
                protocol(t.get("provider"))
                and ident(t.get("field"))
                and type(t.get("agent", False)) is bool,
                "状态源无效",
            )
        if kind == "integer":
            lo, hi = t.get("min", -(2**63)), t.get("max", 2**63 - 1)
            require(integer(lo) and integer(hi) and lo <= hi, "范围无效")
        if kind == "resource":
            require(ident(t.get("resource")), "资源种类无效")
        if kind == "enum":
            v = t.get("values")
            require(
                type(v) is list
                and v
                and all(
                    line(e)
                    or (
                        type(e) is dict
                        and set(e) == {"id", "label"}
                        and ident(e["id"])
                        and line(e["label"])
                    )
                    for e in v
                )
                and len(dict(choices(t))) == len(v),
                "枚举无效",
            )
        if "required" in t:
            require(t["required"] is ("default" not in t), "必填与默认冲突")
        if "default" in t:
            require(kind != "resource" and accepts(t, t["default"]), "默认值无效")


def compatible(src, dst):
    kind = src["type"]
    if kind != dst["type"]:
        return False
    if kind == "enum":
        return dict(choices(src)).keys() <= dict(choices(dst)).keys()
    if kind == "resource":
        return src["resource"] == dst["resource"]
    if kind == "integer":
        return src.get("min", -(2**63)) >= dst.get("min", -(2**63)) and src.get(
            "max", 2**63 - 1
        ) <= dst.get("max", 2**63 - 1)
    return True


def reference(x, t, params, state, prior):
    if type(x) is not dict:
        return accepts(t, x)
    if set(x) == {"param"}:
        src = params.get(x["param"])
    elif set(x) == {"state"}:
        src = state.get(x["state"])
    elif (
        set(x) == {"step", "field"}
        and integer(x["step"])
        and 0 <= x["step"] < len(prior)
    ):
        src = prior[x["step"]].get(x["field"])
    else:
        return False
    return src is not None and compatible(src, t)


def validate(d):
    shape(
        d,
        "version id revision kind interface match launch summary reference state actions bindings ui bridges",
    )
    require(ident(d.get("id")) and revision(d.get("revision")), "身份无效")
    bridges = d.get("bridges", [])
    require(type(bridges) is list and len(bridges) <= 8, "桥接依赖无效")
    seen = set()
    for bridge in bridges:
        shape(bridge, "id version protocol capabilities")
        v = bridge.get("version")
        caps = bridge.get("capabilities")
        require(
            ident(bridge.get("id"))
            and bridge["id"] not in seen
            and bridge.get("protocol") == "ab.bridge@1"
            and type(v) is str
            and len(v.split(".")) == 3
            and all(
                x.isascii()
                and x.isdigit()
                and len(x) <= 5
                and str(int(x)) == x
                and int(x) <= 65535
                for x in v.split(".")
            )
            and type(caps) is list
            and 1 <= len(caps) <= 32
            and all(map(ident, caps))
            and len(caps) == len(set(caps)),
            "桥接声明无效",
        )
        seen.add(bridge["id"])
    for key in ("summary", "reference"):
        require(key not in d or line(d[key]), "说明无效")
    if d.get("kind") == "application":
        ui = d.get("interface")
        if ui == "virtual":
            require("match" not in d, "虚拟应用不能声明进程")
        else:
            require(
                ui in ("tui", "cli", "gui")
                and type(d.get("match")) is list
                and d["match"]
                and all(map(line, d["match"])),
                "应用身份无效",
            )
        if "launch" in d:
            launch = d["launch"]
            shape(
                launch, "title requires" if ui == "virtual" else "title requires argv"
            )
            require(
                line(launch.get("title"))
                and type(launch.get("requires")) is list
                and all(map(ident, launch["requires"])),
                "启动依赖无效",
            )
            if ui != "virtual":
                require(
                    type(launch.get("argv")) is list
                    and launch["argv"]
                    and all(map(line, launch["argv"]))
                    and launch["argv"][0] in launch["requires"],
                    "启动参数无效",
                )
    else:
        require(
            d.get("kind") in ("service", "device")
            and not d.keys() & {"interface", "match", "launch"},
            "种类或入口无效",
        )
    state = d.setdefault("state", {})
    types(state, "state")
    for n, a in d["actions"].items():
        shape(a, "label implements when agent composable parameters returns run verify")
        require(
            ident(n)
            and not n.startswith("user.")
            and line(a.get("label"))
            and all(type(a.get(k, False)) is bool for k in ("agent", "composable")),
            "动作无效",
        )
        require("implements" not in a or ident(a["implements"]), "语义无效")
        types(a.setdefault("parameters", {}), "param")
        types(a.setdefault("returns", {}), "return")
        require(
            type(a.setdefault("when", {})) is dict
            and all(k in state and accepts(state[k], v) for k, v in a["when"].items()),
            "条件无效",
        )
        run = a.get("run")
        require(type(run) is dict, "缺少执行方式")
        if run.get("executor") == "process.argv@1":
            validate_process(a)
            continue
        if run.get("type") == "sequence":
            shape(run, "type steps")
            steps = run.get("steps")
            require(
                type(steps) is list and 1 <= len(steps) <= 16 and "verify" not in a,
                "组合无效",
            )
            for s in steps:
                shape(s, "target revision action args")
                require(
                    ident(s.get("target"))
                    and ident(s.get("action"))
                    and revision(s.get("revision"))
                    and type(s.get("args")) is dict,
                    "步骤无效",
                )
        else:
            extra = ""
            if run.get("executor") in ("ab.bridge@1", "wayland@1"):
                if run.get("method") == "input.key":
                    extra = " key"
                    require(ident(run.get("key")), "按键无效")
                elif run.get("method") == "terminal.exec":
                    extra = " program"
                    require(ident(run.get("program")), "程序无效")
            shape(run, "type executor method" + extra)
            require(
                run.get("type") == "call"
                and protocol(run.get("executor"))
                and ident(run.get("method")),
                "执行方式无效",
            )
        if "verify" in a:
            v = a["verify"]
            require(
                type(v) is dict
                and integer(v.get("timeout_ms"))
                and 1 <= v["timeout_ms"] <= 30000,
                "验证期限无效",
            )
            if v.get("receipt") is True:
                shape(v, "receipt timeout_ms")
            else:
                shape(v, "field equals timeout_ms")
                require(
                    v.get("field") in state
                    and reference(
                        v.get("equals"), state[v["field"]], a["parameters"], {}, []
                    ),
                    "验证目标无效",
                )

    if "ui" in d:
        forms(d)


def forms(d):
    ui = d.get("ui", {})
    shape(ui, "type primary fields")
    primary = ui.get("primary")
    if "ui" in d:
        require(
            ui.get("type") == "form"
            and primary in d["actions"]
            and type(ui.get("fields", [])) is list,
            "主动作或字段无效",
        )
    result = []
    for name in sorted(d["actions"], key=lambda n: (n != primary, n)):
        a = d["actions"][name]
        params = a["parameters"]
        order = {}
        if name == primary:
            for f in ui.get("fields", []):
                shape(f, "parameter presentation")
                k = f.get("parameter")
                require(k in params and k not in order, "悬空或重复字段")
                t = params[k]
                allowed = {
                    "integer": {"number"},
                    "enum": {"select", "segmented"},
                    "string": {"text"},
                    "boolean": {"switch"},
                    "resource": {"picker"},
                }[t["type"]]
                if t["type"] == "integer" and {"min", "max"} <= t.keys():
                    allowed.add("slider")
                if t.get("resource") in ("image", "video"):
                    allowed.add("media_picker")
                require(
                    "presentation" not in f or f["presentation"] in allowed,
                    "控件类型不匹配",
                )
                order[k] = f.get("presentation")
        for k in sorted(params):
            order.setdefault(k, None)
        result.append(
            {
                "action": name,
                "label": a["label"],
                "fields": [
                    {"parameter": k, "spec": params[k], "presentation": v}
                    for k, v in order.items()
                ],
            }
        )
    return result


class Catalog:
    def __init__(self, items):
        self.index = {}
        for item in items:
            require(item.id not in self.index, "重复标识")
            self.index[item.id] = item
        for item in self.index.values():
            if item.version == 2:
                for name, a in item.actions.items():
                    self.template(item.id, name, a.get("agent", False))

    def bridge_plan(self):
        plan = {}
        for item in self.index.values():
            if item.version == 2:
                for dep in item.data.get("bridges", []):
                    refs = plan.setdefault(dep["id"], [])
                    require(
                        not refs or refs[0]["version"] == dep["version"], "桥接版本冲突"
                    )
                    refs.append(dep)
        return plan

    def template(self, target, name, agent=False):
        count = 0

        def expand(key, path):
            nonlocal count
            count += 1
            require(
                count <= 32 and len(path) < 8 and key not in path, "引用循环或计划过大"
            )
            item = self.index.get(key[0])
            require(item and item.version == 2 and key[1] in item.actions, "缺少引用")
            a = item.actions[key[1]]
            require(
                (not path or a.get("composable")) and (not agent or a.get("agent")),
                "组合不可用",
            )
            children = []
            prior = []
            for step in a["run"].get("steps", []):
                child = expand((step["target"], step["action"]), path + [key])
                params = child["spec"]["parameters"]
                args = step["args"]
                require(
                    child["revision"] == step["revision"]
                    and args.keys() <= params.keys(),
                    "修订或参数无效",
                )
                for k, t in params.items():
                    require(
                        reference(
                            args[k], t, a["parameters"], item.data["state"], prior
                        )
                        if k in args
                        else "default" in t,
                        "引用类型无效",
                    )
                prior.append(child["spec"]["returns"])
                children.append(child)
            if prior:
                require(
                    all(
                        k in prior[-1] and compatible(prior[-1][k], t)
                        for k, t in a["returns"].items()
                    ),
                    "组合返回不兼容",
                )
            return {
                "id": key[0],
                "revision": item.data["revision"],
                "action": key[1],
                "state": item.data["state"],
                "spec": a,
                "children": children,
            }

        return expand((target, name), [])

    def plan(self, target, name, args, state, agent=False):
        node = self.template(target, name, agent)
        spec = node["spec"]
        require(
            all(
                type(state.get(k)) is type(v) and state[k] == v
                for k, v in spec["when"].items()
            ),
            "条件不满足",
        )
        return node, normalize(spec["parameters"], args)


def validate_process(a):
    run = a["run"]
    shape(run, "type executor method program argv output")
    require(run.get("type") == "call" and run.get("method") == "run", "进程方法无效")
    out = run["output"]
    shape(out, "from as suffix")
    src, dst = out["from"], out["as"]
    params = a["parameters"]
    require(
        ident(src)
        and ident(dst)
        and params[src]["type"] == "resource"
        and len(a["returns"]) == 1
        and a["returns"][dst]["type"] == "resource",
        "资源槽位无效",
    )

    def mapped(x, suffix=False):
        def safe(s):
            if not line(s):
                return False
            if not suffix:
                return not s.startswith("-")
            return (
                1 < len(s) <= 80
                and s[0] in "-._"
                and ".." not in s
                and s.isascii()
                and all(c.isalnum() or c in "._-" for c in s)
            )

        if type(x) is str:
            return safe(x)
        shape(x, "param map")
        t = params[x["param"]]
        return (
            t["type"] == "enum"
            and type(x["map"]) is dict
            and x["map"].keys() == dict(choices(t)).keys()
            and all(safe(v) for v in x["map"].values())
        )

    require(mapped(out["suffix"], True), "输出命名无效")
    verify = a["verify"]
    shape(verify, "timeout_ms probe")
    require(
        integer(verify["timeout_ms"]) and 1 <= verify["timeout_ms"] <= 30000,
        "验证期限无效",
    )
    probe = verify["probe"]
    shape(probe, "program argv checks")
    for cli in (run, probe):
        args = cli["argv"]
        require(
            ident(cli["program"]) and type(args) is list and 1 <= len(args) <= 128,
            "进程参数无效",
        )
        require(
            args.count({"input": src}) == int(cli is run)
            and args.count({"output": dst}) == 1,
            "资源引用错误",
        )
        for x in args:
            require(
                (line(x) and len(x.encode()) <= 4096)
                or x in ({"input": src}, {"output": dst})
                or (type(x) is dict and mapped(x)),
                "进程参数错误",
            )
    require(
        type(probe["checks"]) is list and 1 <= len(probe["checks"]) <= 16,
        "探针条件数量无效",
    )
    for test in probe["checks"]:
        shape(test, "path equals integer_gt")
        path = test["path"]
        require(
            type(path) is list
            and 1 <= len(path) <= 8
            and all(ident(k) or (integer(k) and 0 <= k <= 1024) for k in path),
            "结果路径无效",
        )
        value = test.get("equals")
        require(
            len(test) == 2
            and (
                integer(test.get("integer_gt"))
                or integer(value)
                or type(value) is bool
                or line(value)
            ),
            "验证条件无效",
        )
