"""AB Recipe v2 的纯值约束。资源授权由宿主另行核验。"""

import re


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ident(v):
    return (
        type(v) is str
        and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", v) is not None
    )


def line(v):
    return type(v) is str and v.isprintable() and bool(v.strip())


def integer(v):
    return type(v) is int and -(2**63) <= v < 2**63


def choices(t):
    return [(v, v) if type(v) is str else (v["id"], v["label"]) for v in t["values"]]


def accepts(t, v):
    kind = t["type"]
    if kind == "integer":
        return integer(v) and t.get("min", -(2**63)) <= v <= t.get("max", 2**63 - 1)
    if kind == "boolean":
        return type(v) is bool
    if kind == "enum":
        return type(v) is str and v in dict(choices(t))
    if kind == "string":
        return line(v) and len(v.encode()) <= 4096
    if kind == "resource":
        return (
            type(v) is dict
            and set(v) == {"handle", "resource"}
            and ident(v["handle"])
            and v["resource"] == t["resource"]
        )
    return False


def normalize(specs, args):
    require(type(args) is dict and args.keys() <= specs.keys(), "未知参数")
    out = {}
    for name, t in specs.items():
        v = args.get(name, t.get("default"))
        require(accepts(t, v), "参数不合法或缺失 " + name)
        out[name] = v
    return out


def resolve(x, params, state, results):
    if type(x) is not dict:
        return x
    if set(x) == {"param"}:
        return params[x["param"]]
    if set(x) == {"state"}:
        return state[x["state"]]
    if (
        set(x) == {"step", "field"}
        and type(x["step"]) is int
        and 0 <= x["step"] < len(results)
    ):
        return results[x["step"]][x["field"]]
    raise ValueError("无效引用")


def enabled(action, state, fields):
    """只检查已知条件及组合所引用的状态。缺失、错误类型均不满足。"""
    return (
        type(state) is dict
        and all(
            type(state.get(k)) is type(v) and state[k] == v
            for k, v in action["when"].items()
        )
        and all(accepts(t, state.get(k)) for k, t in fields.items())
    )
