"""从相同示例分别测量导入、首次读取、状态筛选与按键查表。"""

import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from timeit import repeat
from ab_manuscript import Manuscript, Runtime

root = Path(__file__).resolve().parent


def load():
    return Manuscript(root / "examples/vim.abm", root / "user/vim.abm")


with TemporaryDirectory() as tmp:
    path = Path(tmp) / "vim"
    load().build(path)
    app = Runtime(path)
    state = {"mode": "normal", "saved": True, "named": True, "filetype": "python"}
    keys = app.inputs(state)
    ctx = app.context(state)
    print("各段字节数", {p.stem: p.stat().st_size for p in sorted(path.iterdir())})
    print(
        "动态 JSON 字节数",
        len(json.dumps(ctx, ensure_ascii=False, separators=(",", ":")).encode()),
    )
    for title, fn, n in [
        ("解析两份源配置", load, 40),
        (
            "新实例读取 Agent 段并构造上下文（系统文件缓存已热）",
            lambda: Runtime(path).context(state),
            500,
        ),
        ("复用 Agent 段构造上下文", lambda: app.context(state), 10000),
        ("按状态更新键表", lambda: app.inputs(state), 10000),
        ("查表", lambda: keys.get("A"), 100000),
    ]:
        print(
            title, round(median(repeat(fn, number=n, repeat=5)) * 1e6 / n, 3), "微秒/次"
        )
