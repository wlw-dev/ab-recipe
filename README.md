# AB Profile · 0.2 讨论稿

一种面向 TUI、CLI 和 GUI 应用的开放描述格式。一个应用可以声明如何识别它、当前提供哪些动作以及怎样调用。手柄、按键提示、全局助手都从这些信息中选择各自需要的部分。格式独立于窗口管理器、终端、传输协议和模型厂商。

这里有规范草案、五个示例、两个个人覆盖示例及只生成计划的 Python 参考实现。支持基础层、Fn 层、轮盘、按需读取和依赖计划。它不监听设备，不操作真实应用。格式仍可变更。

## 从 A 键开始

| 当前上下文 | 应用原始定义 | 加载个人覆盖后 |
|---|---|---|
| Bash 等待新命令，输入为空 | 未绑定 | 送入 top 并提交这一行 |
| top 交互主界面 | B 退出 | 保持 |
| Vim 普通模式，已保存且有文件名的 Python 文件 | A 进入插入 | A 运行当前文件，X 进入插入 |
| Vim 插入模式 | B 返回普通模式 | 保持，方向键不会写入 hjkl |
| 查看器，可放大 | A 调用应用放大动作 | 保持 |

在 Python 3.11+ 环境中运行。

```sh
python3 -m pip install -r requirements.txt
python3 ab_profile.py examples/bash.profile --overlay user/bash.profile --state '{"mode":"prompt","line_empty":true}'
python3 ab_profile.py examples/vim.profile --overlay user/vim.profile --state '{"mode":"normal","named":true,"filetype":"python","saved":true}'
python3 -m unittest discover -s tests -v
python3 bench.py
```

[规范草案](SPEC.md) · [Bash 覆盖](user/bash.profile) · [Vim 覆盖](user/vim.profile) · [MIT](LICENSE)


## 运行期分区

在导入阶段解析完整源文件。运行时使用 Runtime 按段读取。只使用已由本机导入和校验的缓存。以下示例在临时目录里演示 Agent 独立读取和依赖解析。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from ab_profile import Profile, Runtime

with TemporaryDirectory() as tmp:
    vim = Path(tmp) / "vim"
    Profile("examples/vim.profile", "user/vim.profile").build(vim)
    app = Runtime(vim)
    print(app.context({"mode":"normal", "named":True}))
    assert set(app.loaded) == {"agent"}
    top = Path(tmp) / "top"
    Profile("examples/top.profile").build(top)
    print(Runtime(top).installation(set(), {"top":"procps"}))
```

运行 `python3 bench.py` 复测各阶段。示例的键位、执行参数和安装信息不进入动态上下文。基础动作与个人动作均需显式声明 `agent: true` 才会公开。启动计划不会真正安装软件。
