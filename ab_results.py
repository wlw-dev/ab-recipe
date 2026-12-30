"""对本机已校验的 v2 模板演练参数和结果。证据来源、时限和顺序由宿主保证。"""

import re

from ab_values import accepts, enabled, integer, normalize, require, resolve
from capability import return_slots, state_args


def _matches(test, value):
    for part in test["path"]:
        if type(part) is int:
            if type(value) is not list or part >= len(value):
                return False
        elif type(value) is not dict or part not in value:
            return False
        value = value[part]
    if "equals" in test:
        expected = test["equals"]
        return type(value) is type(expected) and value == expected
    if type(value) is str:
        if not re.fullmatch(r"-?(0|[1-9][0-9]{0,18})", value):
            return False
        value = int(value)
    return integer(value) and value > test["integer_gt"]


def verify_result(node, args, evidence, outputs):
    """仅接受同请求、同目标、时限内的业务证据。交付成功不等于验证成功。"""
    spec = node["spec"]
    require(spec["run"]["type"] == "call" and "verify" in spec, "缺少叶子验证声明")
    params = normalize(spec["parameters"], args)
    verify = spec["verify"]
    require(type(evidence) is dict, "缺少验证证据")
    if "field" in verify:
        field = verify["field"]
        state = evidence.get("state")
        expected = resolve(verify["equals"], params, {}, [])
        ok = (
            set(evidence) == {"state"}
            and type(state) is dict
            and accepts(node["state"][field], state.get(field))
            and state[field] == expected
        )
    elif "probe" in verify:
        ok = (
            "probe" in evidence
            and evidence.keys() <= {"probe", "same_bytes"}
            and all(
                _matches(test, evidence["probe"]) for test in verify["probe"]["checks"]
            )
            and ("same_bytes" not in verify or evidence.get("same_bytes") is True)
        )
    else:
        ok = set(evidence) == {"receipt"} and evidence["receipt"] is True
    require(ok, "业务验证未通过")
    return normalize(spec["returns"], outputs)


def _check_results(node, results, count):
    require(
        node["spec"]["run"]["type"] == "sequence" and len(results) == count,
        "步骤尚未完成或顺序错误",
    )
    for child, output in zip(node["children"], results):
        normalize(child["spec"]["returns"], output)


def step_args(node, index, args, state, results, *, file_view=None):
    """results 仅含已验证的连续前缀。跨类型文件视图必须由宿主核验后签发。"""
    require(integer(index) and 0 <= index < len(node["children"]), "步骤不存在")
    _check_results(node, results, index)
    spec = node["spec"]
    require(enabled(spec, state, state_args(node, spec)), "组合条件或状态已变化")
    params = normalize(spec["parameters"], args)
    target = node["children"][index]["spec"]["parameters"]
    supplied = {}
    for name, ref in spec["run"]["steps"][index]["args"].items():
        value = resolve(ref, params, state, results)
        if type(ref) is dict and "step" in ref:
            i, field = ref["step"], ref["field"]
            src = node["children"][i]["spec"]["returns"][field]
            if (
                src.get("carrier") == "file"
                and src["resource"] != "file"
                and target[name].get("resource") == "file"
            ):
                require(file_view is not None, "缺少受管文件视图")
                value = file_view(i, field, dict(value))
        supplied[name] = value
    return normalize(target, supplied)


def sequence_outputs(node, results):
    """只投影声明的返回字段，不从 JSON 推断证据可信度。"""
    _check_results(node, results, len(node["children"]))
    spec = node["spec"]
    outputs = {name: results[i][field] for name, i, field in return_slots(spec)}
    return normalize(spec["returns"], outputs)
