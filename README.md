# AB Recipe · 0.3 草案

[跨宿主验收与版本交接](docs/integration.md) · [原生应用接入](docs/native-apps.md) · [共享测试数据](fixtures/compat)

文件扩展名统一为 `.abr`。旧后缀不再加载。文件内的 `version` 标识描述格式版本。

面向软件、服务和设备的开放能力描述。人和助手共享状态、动作与结果条件。宿主决定实例、权限、交付和验证。参见 [规范](SPEC.md)、[结构定义](schema-v2.json) 与 [v2 示例](examples/v2)。

系统入口可在没有 Recipe 时独立启动。可选描述补充交互，深度集成按需使用现有接口或 Bridge。安装与执行分别由目标宿主授权。

- [浏览器](examples/v2/browser.abr) 没有独立启动项。手动、语音提议与表单可共用打开网址动作，标签页静音另需可靠状态。
- [压缩后备份](examples/v2/pipeline.abr) 通过命名步骤传递受管文件，映射两个独立返回值，发布备份前验证内容一致。
- [压缩器](examples/v2/compressor.abr) 引用 [FFmpeg](examples/v2/ffmpeg.abr)，宿主从参数离线生成表单。另有 [cp 与 stat](examples/v2/copy.abr) 共用进程协议。
- [Bash](examples/v2/bash.abr) 和 [Vim](examples/v2/vim.abr) 引用独立在线组件，[htop](examples/v2/htop.abr) 只用通用按键。
- [音量设备](examples/v2/audio.abr) 演示带参数动作和同目标回读。

Python 参考实现只处理数据。通过 [capability.py](capability.py) 投影状态、筛选需求和准备计划，通过 [ab_results.py](ab_results.py) 演练步骤参数、检查业务证据并投影结果。Rust 消费方见 [AB Core](https://github.com/wlw-dev/ab-core)，Linux 宿主见 [AB DE](https://github.com/wlw-dev/ab-de)。

## 本仓检查

Python 3.11+。运行参考实现只需 requirements.txt。开发检查另用 jsonschema，安装后可离线运行。下面的命令不依赖同级仓库。

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests -v
python3 check_schema.py
```

[夹具生成脚本](fixtures/build.py) 会写入同级 ab-core，仅由 Core 负责人对齐版本后运行。本仓的 JSON 用例可直接读取。

## version 1 与个人覆盖

### 从 A 键开始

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
python3 ab_recipe.py examples/bash.abr --overlay user/bash.abr --state '{"mode":"prompt","line_empty":true}'
python3 ab_recipe.py examples/vim.abr --overlay user/vim.abr --state '{"mode":"normal","named":true,"filetype":"python","saved":true}'
python3 bench.py
```

[规范草案](SPEC.md) · [Bash 覆盖](user/bash.abr) · [Vim 覆盖](user/vim.abr) · [MIT](LICENSE)


## 运行期分区

在导入阶段解析完整源文件。运行时使用 Runtime 按段读取。只使用已由本机导入和校验的缓存。以下示例在临时目录里演示 Agent 独立读取和依赖解析。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from ab_recipe import Recipe, Runtime

with TemporaryDirectory() as tmp:
    vim = Path(tmp) / "vim"
    Recipe("examples/vim.abr", "user/vim.abr").build(vim)
    app = Runtime(vim)
    print(app.context({"mode":"normal", "named":True}))
    assert set(app.loaded) == {"agent"}
    top = Path(tmp) / "top"
    Recipe("examples/top.abr").build(top)
    print(Runtime(top).installation(set(), {"top":"procps"}))
```

运行 `python3 bench.py` 复测各阶段。示例的键位、执行参数和安装信息不进入动态上下文。基础动作与个人动作均需显式声明 `agent: true` 才会公开。启动计划不会真正安装软件。
