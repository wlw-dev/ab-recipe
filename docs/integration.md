# AB Recipe 整合计划 · 开放规范与兼容用例

**目标**　同一份 `.abr` 可以让独立 Linux 桌面 AB DE 和无头 AB Server 理解相同动作。AB Client 通过 Server 使用已授权能力。标准允许第三方独立实现，保持与特定 UI、传输协议、系统发行版和模型无关。下方勾选仅表示本仓数据与模拟验收完成。规范变更以 [SPEC.md](../SPEC.md) 为准。

[版本与共享用例](#版本与共享用例) · [原生接入指南](native-apps.md) · [检查命令](../README.md#本仓检查)

## 移动端触屏与桌面多输入

同一份描述服务于 AB Client 的纯触屏工作空间与 DE 的触屏、键盘和手柄。动作名称、参数、状态条件和结果应能脱离具体按键被理解。逻辑绑定继续供支持它们的宿主使用，Client 可直接展示可用动作，无需生成虚拟手柄事件或维护手机版 Recipe。

示例与检查用例中使用“进入插入模式”等动作名称。检查只读取动作与约束的消费方是否能构建可点按的选项，同时保留 DE 的逻辑键用例。具体手势、热区、主题、屏幕布局及确认流程归宿主。应用声明不得决定用户是否已经确认操作。

## 首轮任务 · 固定 Vim 行为

- [x] 对照 [Vim 示例](../examples/v2/vim.abr)、[结构定义](../schema-v2.json)和 [Python 参考实现](../capability.py)。当前起点是 revision 4、org.ab.vim 1.0.2、`ab.bridge@1`。先核验现有格式能否完整表达需求，避免为手机另写一份描述。
- [x] 在 [v2 测试](../tests/test_v2.py) 中复用或补齐下表的正反例。输出供其他语言实现消费的输入和预期结果。列出适用动作 ID、所需状态、回读条件及助手可见范围。分清定义合法、条件成立、实例可执行三个阶段。
- [x] 核对手动动作与助手公开范围。以 `save` 为例，普通模式且已修改才满足条件，未标记 `agent: true` 的动作不得因出现在手动菜单就导出给助手。向助手提供状态时同样遵守字段公开规则。

| 状态或能力 | 预期 |
|---|---|
| `mode=normal` | 允许 `insert`，排除 `normal`，执行后应回读 `insert` 模式 |
| `mode=insert` | 允许 `normal`，排除 `insert`，执行后应回读 `normal` 模式 |
| 模式缺失或未知 | 不推测模式，不给出依赖该状态的可执行动作 |
| 组件版本冲突、缺少所需方法 | 显式报告依赖冲突或能力缺失，宿主停用相关动作，普通终端仍可使用 |

## 原生应用接入

与 Vim 兼容用例并行。Linux 与 Android 的基础发现、显示和启动由平台提供。普通应用可以完全没有 `.abr`。扩展描述的目标是让同一动作能被不同宿主理解。

- [x] 写出三个对照样例。无描述时由系统打开浏览器。有可用的系统接口时可请求打开网址。需要内部状态的动作仅在提供方可用且宿主核实授权后开放。第一种是宿主行为用例，无需生成占位文件。
- [x] 核对现行格式能否描述可选增强动作、参数和能力缺失。用浏览器作为通用例子，桌面入口 ID、Android 包名、Intent、安装渠道与设备授权留在适配层。不能按同名推断身份，不能因声明动作自动授权。保留既有 `launch` 和独立虚拟应用。
- [x] 给 Core、DE、Client 交付可移植语义、正反例和未支持项。缺少描述、匹配冲突、缺少适配器时不提供相应增强动作，基础启动不受影响。参考实现只验证其负责的语义，系统启动由宿主验收。

示意语法明确标记为提案。优先以现有规范和测试交付，确需新字段再同步规范、Schema、参考实现及旧版兼容说明。此任务不要求每个应用都开发一个 Bridge。

## 接入原则与下一轮

优先复用现有接口。普通应用可由桌面依据 `.desktop` 启动。能通过受限进程参数、现有服务或通用协议表达的动作，先用通用适配。确需应用内部状态时才声明可选 Bridge。组件来源、安装授权、窗口身份、网络报文和物理键表留在宿主。新协议有实际实现与测试后再纳入规范。

第二轮使用[压缩后备份](../examples/v2/pipeline.abr)验证组合可移植性。固定所引描述的修订，覆盖参数次序、命名步骤、受管文件传递、两份输出与内容验证。缺少目标能力、无效引用与越权公开均需反例。说明任何新增字段的版本、旧实现处理方式和迁移路径。

## 验收与交接

在本仓运行 `python3 -m unittest discover -s tests -v`。交付示例修订、摘要、用例、预期结果及兼容性说明给 Core、DE 和 Server。若只增加测试，不改描述版本。修改规范时同步 Schema、参考实现、示例及迁移说明。

**并行协作**　[夹具生成脚本](../fixtures/build.py)会写入同级 ab-core 仓库。整合期间由 Core 负责人在确认 Recipe 版本后运行并审查生成差异，Recipe 负责人只交付本仓输入。五仓工作区总计划位于 `ab-de/docs/integration.md`。

## 版本与共享用例

工作树基线为 `4b5d026`，含已有未提交的 Vim、命名步骤、文件载体、字节校验和组合示例。单独检出该提交不包含本轮全部输入。文件版本仍为 2，规范仍为 0.3 草案。没有新增 .abr 字段。对旧版仍使用 [v1 规范](../SPEC-v1.md)、个人覆盖及原有测试。旧缓存需从受信源重建，特别是含状态实参的组合。

共享数据文件均为 UTF-8 JSON。用 `source` 取 `examples/v2/<source>.abr` 原始字节，按 SHA-256 比对。定义 ID 取文件内部的 `id`，可能与文件名不同。集合预期按 ID 排序，步骤、参数显示次序按数组比较。用例中的名称、证据、句柄和模拟能力只用于测试，不属于 .abr 语法或网络协议。

| 数据 | 使用方与断言 |
|---|---|
| [vim.json](../fixtures/compat/vim.json) | Core、DE、Server 和 Client 对照状态、手动候选、逻辑输入、助手投影、首轮远端手动子集、回读及 Bridge 缺失 |
| [browser.json](../fixtures/compat/browser.json) | Core、DE、Client 对照无描述、无启动项的增强描述、同名多入口、摘要失效、冲突及适配器缺失 |
| [pipeline.json](../fixtures/compat/pipeline.json) | 各计算节点核对依赖、表单、参数、文件传递、证据和两份输出 |
| [cases.json](../fixtures/cases.json) | 源文件名、旧片段、新片段三元组。只替换首处，解析或目录校验须拒绝。覆盖循环之外的引用、类型、界面和越权等错误，循环另由单元测试构造 |
| [structure.json](../fixtures/structure.json) | 同样只换首处。Schema 和 Python 都应拒绝。跨定义引用、资源授权、采样可信度不能仅靠 Schema 判断 |

在 Recipe 根目录运行 `python3 -B fixtures/build.py --check` 可只读核对同级 Core 的共享用例。更新时运行 `python3 -B fixtures/build.py`，再在 Core 运行 `cargo test --test compat`。保留 sources、old 和 invalid，新增 `compat.vim`、`compat.browser`、`compat.pipeline` 三组数据。浏览器加入 sources，既有 Vim 输入不变。Python 消费示例见 [test_compat.py](../tests/test_compat.py)。

### Vim 的两个固定输入

| 用途 | 修订 | org.ab.vim | 原文 SHA-256 |
|---|---|---|---|
| Recipe 与 Core 现有回归基线 | 4 | 1.0.2 | `355c5f8bd6e470f63c8dd698d67ff4a16a85b4de8c009fb464211a6e0015784a` |
| 对齐当前 DE 的联合验收输入 | 5 | 1.0.3 | `47dc4607df9b0cd7a8f9d8ae4a1b0e93fba3b94620144de8558c8094644a1ee4` |

均使用 `ab.bridge@1`。第二份以第一份原文仅替换 `revision: 4` 和 `version: 1.0.2` 对应的值，在独立目录加载。两组动作一致，不能互换组件、同时注册同一 ID 或复用旧请求。联调前两端分别审批相同版本的描述和受管组件。若目标节点尚无对应版本，保留普通终端。摘要只用于比对。

- 把 availability 的 sample 当作一次可信的 `ab.bridge@1` 采样。Python 用 `project_state`，Rust 用 `Recipe::project_state`。用两端的 `Recipe.available_actions` 或 `Recipe::available_actions` 比较 manual、agent 和 remote_manual，用 context 比较 public_state。Python 的 keep 回调只能进一步缩小候选。完整的 activate、sections、template 和 plan 结果仅供本地使用。最后一项模拟仅允许 insert、normal 的远端策略。dictate 没有按键绑定，仍属于手动候选。modified、blank、buffer、tick 只供本地判断。
- actions 列出关键条件、方法和回读。insert 与 normal 在 150 ms 内读取同一实例的新 mode。verification 中的 verified 只判断声明的业务条件。save、recent、quit 未声明 verify，不能按通用验证规则报成功。保存为新文稿仅允许普通模式且有修改，关闭要求明确未修改，最近文稿还要求空白。宿主与组件须在执行时重查原缓冲区、变更和未保存保护。不能从旧状态推断保存成功或强制退出。
- preflight 使用普通模式。exact 为当前版本完整组件，other_version 为另一组版本，other_protocol 为 `ab.bridge@2`，missing_method 只声明 state.get，missing 为无组件。live 单独表示本次连接能力。版本、协议、组件能力或必要的实时方法不满足就不提供远端动作。超时、切换、重连或撤权需要宿主另测，过期采样不得传给验证函数。

### 浏览器的关联与回退

`entries[].key` 依次为节点、来源、稳定入口 ID。每个键单独查询目标节点目录。`links` 为空表示没有关联，exact 表示已核实的 ID 与摘要，stale 表示摘要失效。Python 的 `Catalog.native_recipe` 接收同一键的全部 `(id, digest)` 或 None 报告，Rust 可用 `AppDirectory`。native 为宿主独立提供的能力，launch 和 open_url 不依赖 Recipe。tabs 在本例表示可读静音状态并可调用静音。manual 和 agent 仅列附加动作。移除描述时清空这些动作并保留原生操作。浏览器名称、接口和授权均为模拟，见[平台接入说明](native-apps.md)。

### 压缩与备份

本轮固定 `archive@1`、`ffmpeg@2`、`copy@2`（此处数字指各定义的 revision）。当前 ffmpeg 和 copy 原文摘要与 DE 的 70-ffmpeg、75-copy 已比对一致。基线提交中的旧 ffmpeg 也标为修订 2，但尚未声明文件载体，摘要不同。必须按 [sources 清单](../fixtures/compat/pipeline.json) 核对全部文件，旧文件不能直接参与该组合。后续变更应提高修订并同步精确引用。

1. 在每个节点独立导入三份描述。只复制描述和依赖清单，不带走上个节点的授权、路径和句柄。按 `launch.requires` 列出命令，缺少时给出可确认的来源和未解析项。由用户另行确认安装并重新检查。ffmpeg 编码器、ffprobe 输出、cp 与 stat 的参数兼容性，受管文件能力和不覆盖发布也需实测。
2. `forms` 得到唯一必填项 source。组合固定 standard 和 backup，单独的 [compressor](../examples/v2/compressor.abr) 才开放 quality 及其默认值。根动作未公开，即使两个叶子均公开也不可经 Agent 调用。Python `Catalog.plan(..., allow=...)` 与 Rust `Catalog::plan` 每层检查 requirements。逐项去掉 reject_without 中任一能力须拒绝整份计划。未传 allow 仅做静态规划。
3. 每个节点用自己签发的视频句柄。步骤 encode 的输出须在暂存区经 ffprobe 读出首视频流为 h264、包数大于零。通过后独立发布。以 `clip.mov` 为例，结果是 `clip-standard.mp4`。使用 Python `step_args(..., file_view=...)` 或 Rust `step_args_with` 对已验证结果重新核验并签发接收者的 file 视图。回调参数为步骤下标、返回名和原资源。Python 缺少回调时拒绝跨类型传递。不能把原句柄改个类型后直接交付。
4. backup 使用压缩件，输出 `clip-standard.bak`。非空探针和可信的逐字节比较均通过后才发布。每个叶子用 `verify_result`，组合用 `sequence_outputs` 映射 compressed 和 backup_file。invalid_evidence 中的失败均停止后续步骤，不撤销已发布的压缩件。宿主独立检查原件未改、文件可读和副本一致。
5. 限单次请求在同一节点、会话和连接侧顺序执行。跨节点复用只迁移定义。样例证据分别映射到 Rust 的 State、Receipt 或 Probe。实际证据有效期、文件身份、句柄授权、取消、断线后的任务与结果恢复由宿主管理。普通 JSON 无法证明上述事实。

### 验收范围

本仓检查使用 Python 3.12.14、PyYAML 6.0.5 和 jsonschema 4.26.0，覆盖解析、计划、模拟节点、逻辑绑定、证据判断和上下文投影。没有执行平台启动、实际媒体处理、应用安装、真实 Bridge、远程传输或设备部署。Core 负责刷新 Rust 数据和运行 Rust 测试，DE 与 Server 负责同版组件、目标和执行验证，Client 负责本机入口与获准远端菜单。无增强能力时继续使用系统入口或普通终端。
