# 原生应用接入与宿主能力

## 以浏览器为例

1. **普通启动**。平台返回可见的入口及本机启动对象。用户选中后，宿主重新核验该入口并交给系统。没有 Recipe、Bridge、服务器、模型或账号都不妨碍本机操作。未安装时可以另行打开系统获取渠道，用户取消或安装失败就保持缺失，成功后重新发现。
2. **系统打开网址**。即使没有描述，宿主也可通过已有接口提交用户确认的网址。区分“交给系统选择处理程序”和“交给刚选定的浏览器”。后者无法锁定接收者时应停止。仅知道系统已接受请求，就只报告已交付。
3. **可选增强**。[浏览器示例](../examples/v2/browser.abr) 是无 `launch` 的 GUI 描述。关联成功后，手动选择、逻辑 A、表单或经授权的语音提议都指向 `open_url`。未提供必填的 `url` 先收集参数。宿主检查动作、参数、目标、来源和权限，用户可取消。它不覆盖系统入口，也不申请安装。
4. **内部状态不可用**。示例的手动动作 `mute` 仅在同一个标签页可读、支持静音且 `muted=false` 时可用。执行前复核标签页，执行后 500 ms 内回读 `true`。缺状态接口、无读取权限、标签页已换或结果过期，不推测静音状态。保留其他独立可用的动作和系统入口。

### 跨平台用同一个语义

| 宿主 | 基础入口与打开网址 | 缺失时 |
|---|---|---|
| Linux 桌面 | 依据 [Desktop Entry 可见性](https://specifications.freedesktop.org/desktop-entry/latest/recognized-keys.html) 获取入口。确认选定对象支持 URI 后交给 [GIO AppInfo.launch_uris](https://docs.gtk.org/gio/method.AppInfo.launch_uris.html)，由平台处理激活。禁止自行拼接 Exec 或 Shell | 不支持网址时保留普通启动 |
| Android 本机 | 从当前用户空间可见的启动项选择应用。按 [Android 网页 Intent](https://developer.android.com/guide/components/intents-common#Browser) 传递 ACTION_VIEW 和 URI，核实解析结果。隐式分派可能交给其他应用 | 无处理者或目标已卸载时提示，保持本机工作空间可用 |
| 无头 Linux | 默认不假设桌面或图形会话。只有注册了面向指定目标的现有服务或执行器才开放对应动作 | 不把网页下载、终端发键视作打开浏览器 |
| 远程工作空间 | 客户端呈现目标节点获准公开的能力。节点重新校验请求、会话、实例和授权，调用该节点适配器 | 断线使旧选择失效，不改在本机执行，不自动重放 |
| 第三方宿主与 Agent | 从选定应用读取公开动作、参数和必要状态。可自行映射到现有工具或服务 | 不支持协议时不呈现对应提议。继续使用其他单独获准的工具 |

### 哪些内容属于标准

- **v2 现有语法**支持 `interface: gui`、候选 `match`、无启动项的描述、`implements`、带版本的 `call`、参数、状态、回读、输入和表单。示例中 `org.example.Browser` 是虚构候选，不能用于匹配真实 Firefox 安装。无需把各平台 ID 填入文件。
- **示例约定**选用 `web.open_url` 表示请求选定浏览器打开一个网页。参数为 `{"url":"https://example.org/docs?q=a%20b"}`。`example.web@1/open_url` 与 `example.tabs@1/mute` 是演练中的宿主注册项，没有预装执行器或通用注册表。通用 string 只检查文本，不能证明是安全网址。宿主按其 URI 解析器核验绝对 HTTP(S) 地址、主机和目标，拒绝凭据、其他协议及歧义输入。网址和真实调用值不自动加入助手上下文。
- **宿主数据**以（节点、来源、稳定入口 ID）区分条目。来源应区分安装渠道和用户空间。平台对象、名称、图标、可见性、安装渠道、授权和连接代次在本机管理。宿主独立核实唯一对应关系后，才附加受信定义 ID 与原始字节 SHA-256。同一键多份报告的能力取交集，关联矛盾就撤下增强。不同键即使同名也各自保留。刷新、重装和断线撤销旧选择。没有可信对应关系时不得凭名称、图标、列表下标、匹配候选或摘要自动关联。
- **未来提案**可在出现多个实际使用者和一致的验证契约后讨论跨宿主网址协议、URL 参数类型或可信关联清单。本轮没有新增这些语法。现有文件不得携带平台脚本、任意 RPC 地址或凭据。

## 何时需要 Bridge

先查当前应用已有的动作和状态。支持 [GActionGroup](https://docs.gtk.org/gio/iface.ActionGroup.html) 时可核对动作存在性、启用状态和参数类型。也可由适配器把已审核的方法映射到 D-Bus、JSON-RPC、CLI 或 MCP。接口存在仅说明可尝试适配，须另行绑定目标和权限。协议名不能驱动任意网络请求。

对有固定程序、封闭参数、受管文件输出及 JSON 探针的任务，复用 `process.argv@1`。它不支持把任意网址或自由文本插进命令。只需有限按键时可复用目标受限的输入执行器，不能据此声称状态已改变。只有缺少可靠的应用内部读写或执行时保护时，才按需安装独立审批的 Bridge。某个动作需要 Bridge 不影响普通启动。

## Python 最小演练

在仓库根目录运行。示例假设宿主已经核实关联，且只支持提交网址。实际接入时，关联报告来自宿主的受信记录，不能从待审批文件自行生成。

```python
from ab_recipe import Recipe
from capability import Catalog, forms, requirements

app = Recipe("examples/v2/browser.abr")
catalog = Catalog([app])
offered = {("call", "example.web@1", "open_url")}
def allow(recipe, name):
    return requirements(recipe.data, name) <= offered

keep = lambda name: allow(app, name)
assert [row["action"] for row in forms(app.data, state={}, keep=keep)] == ["open_url"]
assert app.context({}, keep=keep)["actions"] == {"open_url": "打开网址"}
node, args = catalog.plan("browser", "open_url", {"url": "https://example.org/"}, {},
                          agent=True, allow=allow)
```

结果是本地计划。实际启动、页面加载、授权与回读由宿主验证。[兼容用例](../fixtures/compat/browser.json) 只检验输入数据和动作投影。
