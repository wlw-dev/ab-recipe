"""AB Recipe 草案的只读参考实现。仅生成动作计划，不向应用发送输入。"""

import hashlib
import json
from pathlib import Path

from ab_values import enabled, line, require


def check_action(action):
    require(
        type(action) is dict
        and set(action)
        in ({"label", "run", "when"}, {"label", "run", "when", "agent"}),
        "动作字段错误",
    )
    require(
        line(action["label"]) and type(action.get("agent", False)) is bool,
        "标签或 agent 设置错误",
    )
    when = action["when"]
    require(
        type(when) is dict and all(type(v) is bool or line(v) for v in when.values()),
        "条件须为字符串或布尔值",
    )
    run = action["run"]
    require(type(run) is dict and line(run.get("type")), "缺少执行方式")
    field = {
        "shell.line": "text",
        "vim.ex": "text",
        "argv": "argv",
        "key": "key",
        "app.action": "name",
    }.get(run["type"])
    require(field and set(run) == {"type", field}, "未知执行方式或参数")
    value = run[field]
    if field == "argv":
        require(
            type(value) is list
            and value
            and line(value[0])
            and all(line(a) or a == {"ref": "selection.path"} for a in value[1:]),
            "argv 无效",
        )
    else:
        require(line(value), "动作只接受单行文本")


def _parse(path):
    import yaml

    class Loader(yaml.SafeLoader):
        def compose_node(self, parent, index):
            if self.check_event(yaml.AliasEvent):
                raise ValueError("不支持 YAML 别名")
            event = self.peek_event()
            if event.anchor is not None or event.tag is not None:
                self.explicit_yaml = True
            return super().compose_node(parent, index)

        def construct_mapping(self, node, deep=False):
            if any(k.tag == "tag:yaml.org,2002:merge" for k, _ in node.value):
                self.explicit_yaml = True
            mapping = super().construct_mapping(node, deep=deep)
            if len(mapping) != len(node.value) or not all(
                type(k) is str for k in mapping
            ):
                raise ValueError("字段名须为不重复的字符串")
            return mapping

    require(Path(path).suffix == ".abr", "仅支持 .abr 文件")
    with Path(path).open("rb") as f:
        raw = f.read(65537)
    text = raw.decode("utf8").replace("\r\n", "\n")
    require(
        len(raw) <= 65536 and text.startswith("---\n"),
        "缺少文件头或超过 64 KiB",
    )
    head, sep, body = text[4:].partition("\n---\n")
    require(sep, "缺少结束标记")
    try:
        loader = Loader(head)
        try:
            data = loader.get_single_data()
        finally:
            loader.dispose()
    except (yaml.YAMLError, RecursionError, OverflowError) as e:
        raise ValueError("YAML 无效") from e
    require(
        type(data) is dict
        and type(data.get("version")) is int
        and data["version"] in (1, 2),
        "版本不支持",
    )
    require(
        type(data.get("actions")) is dict and type(data.get("bindings")) is list,
        "缺少动作或绑定",
    )
    if data["version"] == 2:
        require(
            not getattr(loader, "explicit_yaml", False),
            "不支持 YAML 标签、锚点或合并键",
        )
    return data, body.strip(), hashlib.sha256(raw).hexdigest()


def parse(path):
    data, manual, _ = _parse(path)
    return data, manual


class Recipe:
    def __init__(self, base, overlay=None):
        data, self.manual, self.source_digest = _parse(base)
        self.version = data["version"]
        if self.version == 2:
            import capability

            require(not overlay, "v2 暂不继承旧覆盖")
            try:
                capability.validate(data)
            except (KeyError, TypeError, AttributeError) as e:
                raise ValueError("字段无效") from e
            self.data = data
            self.id = data["id"]
            self.match = data.get("match", [])
            self.launch = data.get("launch")
            self.keys = {}
            self.actions = data["actions"]
            self._state_args = {
                n: capability.state_args(data, a) for n, a in self.actions.items()
            }
            self._apply({"actions": {}, "bindings": data["bindings"]}, False)
            return
        require(
            set(data) - {"launch"}
            == {"version", "kind", "match", "id", "actions", "bindings"}
            and line(data["id"]),
            "应用标识无效",
        )
        self.id = data["id"]
        self.match = data["match"]
        require(
            data["kind"] in ("tui", "cli", "gui")
            and type(self.match) is list
            and self.match
            and all(map(line, self.match)),
            "匹配规则无效",
        )
        self.launch = data.get("launch")
        if "launch" in data:
            launch = self.launch
            require(
                type(launch) is dict
                and set(launch) == {"title", "requires", "argv"}
                and line(launch["title"])
                and all(
                    type(launch[k]) is list and launch[k] and all(map(line, launch[k]))
                    for k in ("requires", "argv")
                )
                and launch["argv"][0] in launch["requires"]
                and all(
                    cap.isascii() and cap.isidentifier() for cap in launch["requires"]
                ),
                "启动入口须声明命令依赖",
            )
        self.actions = {}
        self._state_args = {}
        self.keys = {}
        self._apply(data, False)
        if overlay:
            patch, note = parse(overlay)
            require(
                set(patch) == {"version", "extends", "actions", "bindings"}
                and patch["version"] == 1
                and patch["extends"] == self.id
                and not note,
                "个人覆盖目标不匹配或含说明正文",
            )
            self._apply(patch, True)

    def _apply(self, data, personal):
        for name, action in data["actions"].items():
            require(
                line(name)
                and name.startswith("user.") == personal
                and name not in self.actions,
                "动作命名空间错误",
            )
            check_action(action)
            self.actions[name] = {**action, "agent": action.get("agent", False)}
        seen = set()
        for binding in data["bindings"]:
            require(
                type(binding) is dict and set(binding) == {"trigger", "action"},
                "绑定字段错误",
            )
            trigger = binding["trigger"]
            require(type(trigger) is dict, "触发器无效")
            if trigger.get("kind") == "press":
                layer = trigger.get("layer", "base")
                require(
                    set(trigger) - {"layer"} == {"kind", "key"}
                    and layer in ("base", "fn")
                    and trigger["key"]
                    in ("LEFT", "RIGHT", "UP", "DOWN", "A", "B", "X", "Y", "L3", "R3"),
                    "按键或层无效",
                )
                key = ("" if layer == "base" else "fn:") + trigger["key"]
            else:
                require(
                    set(trigger) == {"kind", "slot"}
                    and trigger["kind"] == "radial"
                    and trigger["slot"] in ("N", "NE", "E", "SE", "S", "SW", "W", "NW"),
                    "轮盘方向或触发器无效",
                )
                key = "radial:" + trigger["slot"]
            require(key not in seen, "重复触发器")
            name = binding["action"]
            require(line(name) and name in self.actions, "动作未定义")
            seen.add(key)
            self.keys[key] = name

    def _candidates(self, state, agent, keep):
        for name, action in self.actions.items():
            if agent and not action.get("agent"):
                continue
            if enabled(action, state, self._state_args.get(name, {})) and (
                keep is None or keep(name)
            ):
                yield name, action

    def activate(self, state, *, keep=None):
        """本地手动绑定和完整动作定义，不适合直接导出。"""
        live = dict(self._candidates(state, False, keep))
        return {k: name for k, name in self.keys.items() if name in live}, live

    def available_actions(self, state, *, agent=False, keep=None):
        """按 ID 投影候选语义，不含绑定、条件、步骤、执行器或实际参数值。"""
        return [
            {
                "id": name,
                "label": action["label"],
                **{k: action[k] for k in ("implements", "parameters") if k in action},
            }
            for name, action in sorted(self._candidates(state, agent, keep))
        ]

    def sections(self):
        # 导入时只解析一次。各消费端独立读取自己的文件。
        labels = {
            n: {"when": a["when"], "label": a["label"]} for n, a in self.actions.items()
        }
        if self.version == 2:
            from capability import forms

            # 缓存只保留本地筛选所需约束，不把组合载荷写入输入或助手分区。
            for name, fields in self._state_args.items():
                if fields:
                    labels[name]["state_args"] = {
                        key: {
                            k: v
                            for k, v in t.items()
                            if k in ("type", "values", "min", "max")
                        }
                        for key, t in fields.items()
                    }

            return {
                "form": forms(self.data),
                "bridges": self.data.get("bridges", []),
                "index": {
                    "app": self.id,
                    "match": self.match,
                    "kind": self.data["kind"],
                    "revision": self.data["revision"],
                },
                "launch": self.launch,
                "input": {
                    "bindings": self.keys,
                    "actions": {n: labels[n] for n in set(self.keys.values())},
                },
                "agent": {
                    "app": self.id,
                    "manual": self.manual,
                    "summary": self.data.get("summary"),
                    "state": {
                        n: {
                            k: v for k, v in t.items() if k not in ("field", "provider")
                        }
                        for n, t in self.data["state"].items()
                        if t.get("agent")
                    },
                    "actions": {
                        n: {**labels[n], "parameters": a["parameters"]}
                        for n, a in self.actions.items()
                        if a.get("agent")
                    },
                },
                "run": self.actions,
                "state": self.data["state"],
            }
        return {
            "index": {"app": self.id, "match": self.match},
            "launch": self.launch,
            "input": {
                "bindings": self.keys,
                "actions": {n: labels[n] for n in set(self.keys.values())},
            },
            "agent": {
                "app": self.id,
                "manual": self.manual,
                "actions": {
                    n: labels[n] for n, a in self.actions.items() if a["agent"]
                },
            },
            "run": {
                n: {"when": a["when"], "run": a["run"]} for n, a in self.actions.items()
            },
        }

    def context(self, state, *, keep=None):
        return context(self.sections()["agent"], state, keep)

    def build(self, directory):
        directory = Path(directory)
        directory.mkdir(mode=0o700)
        for name, data in self.sections().items():
            (directory / (name + ".json")).write_text(
                json.dumps(
                    data, ensure_ascii=False, separators=(",", ":"), sort_keys=True
                ),
                encoding="utf8",
            )


def available(actions, state, keep=None):
    return {
        name: a
        for name, a in actions.items()
        if enabled(a, state, a.get("state_args", {})) and (keep is None or keep(name))
    }


def context(agent, state, keep=None):
    if "state" in agent:
        from ab_values import accepts

        live = available(agent["actions"], state, keep)
        return {
            "app": agent["app"],
            "manual": agent["manual"],
            "summary": agent["summary"],
            "actions": {n: a["label"] for n, a in live.items()},
            "parameters": {
                n: a["parameters"] for n, a in live.items() if a["parameters"]
            },
            "state": {
                k: state[k]
                for k, t in agent["state"].items()
                if accepts(t, state.get(k))
            },
        }
    # 只输出动作语义与必要模式，不复制筛选条件、键位和执行载荷。
    return {
        "app": agent["app"],
        "manual": agent["manual"],
        "state": {"mode": state["mode"]} if line(state.get("mode")) else {},
        "actions": {
            n: a["label"] for n, a in available(agent["actions"], state, keep).items()
        },
    }


class Runtime:
    """一个实例只绑定一份不可变的、由本机校验生成的缓存。"""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.loaded = {}

    def _read(self, name):
        if name not in self.loaded:
            self.loaded[name] = json.loads(
                (self.directory / (name + ".json")).read_bytes()
            )
        return self.loaded[name]

    def context(self, state, *, keep=None):
        return context(self._read("agent"), state, keep)

    def inputs(self, state, *, keep=None):
        section = self._read("input")
        actions = available(section["actions"], state, keep)
        return {k: n for k, n in section["bindings"].items() if n in actions}

    def plan(self, name, state):
        action = self._read("run")[name]
        if action["run"]["type"] == "sequence":
            from capability import state_args

            fields = state_args({"state": self._read("state")}, action)
        else:
            fields = {}
        require(enabled(action, state, fields), "动作条件已变化")
        return action["run"]

    def installation(self, present, providers):
        # present 和 providers 来自宿主的可信能力清单。只返回计划。
        spec = self._read("launch")
        require(spec is not None, "没有启动入口")
        missing = [cap for cap in spec["requires"] if cap not in present]
        unknown = [cap for cap in missing if cap not in providers]
        return {
            "title": spec["title"],
            "unresolved": unknown,
            "packages": list(
                dict.fromkeys(providers[cap] for cap in missing if cap in providers)
            ),
            "argv": None if missing else spec.get("argv"),
        }


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("base")
    p.add_argument("--overlay")
    p.add_argument("--state", type=json.loads, default={})
    p.add_argument("--build", type=Path, help="在新目录生成分区缓存")
    args = p.parse_args()
    app = Recipe(args.base, args.overlay)
    if args.build:
        app.build(args.build)
        raise SystemExit(0)
    keys, live = app.activate(args.state)
    print(
        json.dumps(
            {"buttons": keys, "actions": live, "dynamic": app.context(args.state)},
            ensure_ascii=False,
            indent=2,
        )
    )
