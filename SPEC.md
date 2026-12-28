# AB Manuscript 0.3 草案

0.3 是规范版本。`version: 2` 选择文件语法。`revision` 是单份定义的正整数修订，组合按精确修订引用。接口版本独立，例如 `ab.bridge@1`。本规范同时服务人和助手，宿主可只实现部分协议。识别到声明不代表设备或权限可用。

## 从文件到实例

`.abm` 是最多 64 KiB 的 UTF-8 文件，独占行的 `---` 包围 YAML 头，后面可写 Markdown 手册。只用 JSON 兼容值，禁止重复键、标签、锚点、别名和求值。标识长 1 至 128 个 ASCII 字符，首字符为字母、数字或下划线，其余可含点和连字符。按 [结构定义](schema-v2.json) 和语义规则共同校验。跨文件类型、依赖与权限无法只靠 JSON Schema 判断。

| 字段 | 约束 |
|---|---|
| id、kind | 稳定定义名。类别取 application、service、device |
| interface、match | 应用使用 tui、cli、gui 或 virtual。前三种声明唯一匹配候选，虚拟应用无进程。设备与服务省略两项 |
| launch | 仅显式提供此字段的应用进入启动器。title 和 requires 指定名称及底层命令。进程入口的 argv 首项须已声明。虚拟应用只开宿主表单 |
| bridges | 可选应用内协作依赖，见下文。不能指定 URL 或脚本 |
| state、actions、bindings | 可读状态、动作表和输入绑定。没有按键时写空数组。没有状态时可省略 state |
| summary、正文、reference | 一行摘要、当前手册、可选深入说明。reference 留在本机 |
| ui | 可选表单提示，删除后语义不变 |

设备、会话、前台实例、连接代次、资源授权和本地或远端位置是宿主运行数据。定义不得写入账户密钥、实际连接或授权凭据。宿主选择唯一实例并绑定进程启动身份。目标丢失、多个候选、未连接或协议版本不一致均停止。远端必须有已授权传输和目标端授权，不得回退到本地。

## 状态与参数

[音量设备](examples/v2/audio.abm)展示参数和回读。`boolean`、有符号 64 位 `integer`、`string`、`enum` 不隐式转换。整数 min、max 含端点。枚举 values 可混用字符串和 `{id, label}`，传递稳定值，拒绝重复。参数无 default 即必填，显式 required 须与此一致。默认值和实参经过同一检查，拒绝未知参数。参数和返回值还允许 resource，声明资源种类。句柄形状为 `{resource, handle}`，须由宿主针对本次请求授予，禁止默认句柄和任意路径。

每个状态声明 provider、field、类型和可选 agent。按目标和协议批量读取需要的字段。响应至少包含实际目标、采样时间、修订、值和缺失原因。未知、过期、断开、错误都不能当作 false、0 或前一实例的值。缓存键包含设备、会话、实例代次、定义及修订、协议及版本、字段集合。焦点变化、重连、进程替换或修订变化使关联快照失效。禁止常驻全量轮询。事件可用于失效和关联验证，不能自行授权或发起模型请求。

动作包括局部 ID、label、可选 implements、parameters、returns、when、agent、composable、run、verify。when 是状态字段和同类型值的等值交集。任一字段缺失就禁用，禁止自动回退到别层。agent 和 composable 默认关闭，分别允许发现提议和组合。两者都不能授予执行权。模型仅收当前任务需要的摘要、手册、明确公开的字段、可用动作语义和公开参数约束。不得输出键表、实现、进程身份、历史、资源路径或凭据。没有描述时保留已授权的基础能力，清除旧动作。

## 计划、交付与验证

- `run.type: call` 使用带版本 executor 和局部 method。协议规定固定扩展字段。宿主注册可信适配器，核对接口版本、目标及来源，社区文件不能注册探针。手柄、触摸、键盘与模型可提出相同动作，授权策略分别判断。
- `sequence` 按 steps 顺序执行。每步的 target、revision、action、args 指向明确可组合的动作。实参只允许类型兼容的常量、`{param: name}`、`{state: name}` 或先前已验证结果 `{step: 0, field: name}`。下标从零开始。父动作可声明最后一步同名结果的兼容子集。禁止递归、脚本及任意表达式。最多 8 层、每序列 16 步、共 32 个节点。导入时拒绝重复 ID、缺项、循环和类型冲突。
- 确认绑定单次请求、来源、精确目标、规范化参数、资源和完整计划版本。执行前重新采集关键状态、验证焦点或当前明确选择，逐步重查权限。模型路径每层都要公开。首版组合限同一设备、会话和连接侧。取消、超时、拒绝、失败或未知时停止，保留已完成步骤和效果，不假设回滚，不自动重试。
- verify 指定 1 至 30000 毫秒的 timeout_ms。可用可信的 `receipt: true`、同目标新鲜 `field` 与 `equals` 的常量或参数比较，或下述受控探针。不能用操作前缓存、退出码或发键成功代替业务验证。关联事件须核对请求与目标。
- 参考回执以 request、status、delivered、steps、outputs 表达。status 取 rejected、cancelled、failed、timeout、unknown、delivered、verified 或 already_satisfied。delivered 分别以 false、true、null 表示没有交付、已交付和无法确定。每步保留交付事实与 verification。取消不能抹去已发生的效果。只有验证成功才能把返回值传给下一步。

## 受控进程 process.argv@1

[转码服务](examples/v2/ffmpeg.abm)与[文件副本](examples/v2/copy.abm)使用同一种 method run。宿主须独立批准整个计划及其调用链。program 是受信系统程序标识。argv 每项产生一个参数，最多 128 项。允许固定字符串、单个 `{input: 参数}`、单个 `{output: 返回名}` 和封闭枚举查表 `{param: 名称, map: 映射}`。映射必须完整，动态值不得引入选项。禁止自由文本拼接命令。output 的 from、as 和 suffix 指定原文件、资源返回槽与固定或查表后缀，后缀限定安全字符。

执行器锁定普通输入文件身份，使用同目录私有暂存输出。verify.probe 指定独立 program、仅引用暂存输出的 argv 和有限 checks。逐段 JSON path 区分数组下标与字段名，全部断言必须通过。equals 严格同型。integer_gt 接受整数或规范十进制整数字符串，拒绝布尔、小数、溢出和部分转换。验证计时从探针开始，同时受整体预算约束。成功后以原子、禁止覆盖方式发布，发放新句柄，其余路径清理暂存。探针证明声明的业务条件，不能证明程序安全。argv 本身不隔离文件、网络或权限。没有可信计划或充分隔离就拒绝。

[视频压缩器](examples/v2/compressor.abm)只声明一次 compress。quality 取 high、standard、compact，默认 standard。服务定义 CRF 20、25、31 和所有编码选项，输出同目录的 `<stem>-<quality>.mp4`。探针必须读到首视频流为 h264 且有正数包。任何改变都需重新批准相应描述。

## AB Bridge 1 与在线安装

[终端](examples/v2/bash.abm)和[编辑器](examples/v2/vim.abm)使用 bridges 数组。每个依赖包含 id、精确三段十进制 version、protocol 和 capabilities。每段为 0 至 65535，禁止前导零。每文件最多 8 项，能力列表 1 至 32 项。相同 ID 只解析一个版本，多方共享，冲突拒绝。底层命令依赖与组合目标修订单独处理。[系统监视器](examples/v2/htop.abm)只需受限目标按键。

由宿主从预置信任源或一次确认的独立公钥解析已签名索引，检查有效期、版本、协议、能力和制品摘要。先展示来源、实际代码、权限、参数与变更，再激活受管配置。禁止描述添加信任根、路径、任意安装钩子或隐式提权。组件在应用用户权限下运行。精确版本已核验时直接复用。安装器记录引用关系，原子切换，保留可回滚代次。普通扫描、预览和启动都不能下载。当前范围不含离线整包。

注册时核实对端、会话、前台组、进程启动身份、已批准的集成来源和实际协商能力。每次连接单独编号。RPC 请求含 id、epoch、deadline_ms 和 method，回执回送 id、epoch、ok。state.get 按 fields 一次返回 state。input.key 仅收允许的符号键，input.text 只插入不提交，app.close 须由应用保护未保存内容。执行前复核 require。terminal.exec 在原交互会话内只启动经批准的固定程序，保留工作目录与作业控制。无法预读的条件由应用执行时强制检查。过期、失联、切换、取消和重连都不得重放。监听端不得允许模型直接调用输入协议。

## 自动表单与输入

L1 按动作和类型生成标准操作页。布尔开关，整数步进或有界滑块，短枚举分段、长枚举列表，字符串输入，资源用受限选择器，状态只读，无参动作生成按钮。依次支持选择、预览、确认、取消、结果与错误。无可靠进度时只展示忙碌状态。

L2 可选 `ui.type: form`，primary 指定既有动作。fields 中 parameter 引用该动作参数，presentation 可选 switch、number、slider、select、segmented、text、picker 或 media_picker。类型不符、重复和悬空引用报错。未列出的参数自动补齐。空间不足时回退到等价控件。禁止脚本、样式和像素布局。表单离线按需投影，无模型依赖。

绑定沿用基础层、fn 层和轮盘槽位，保留 Menu、LB、RB、LT、RT 与未分配的 Start、Select。切换层后无绑定就不执行。应用键由当前目标决定。

## 迁移

[旧版规则](SPEC-v1.md)保留 version 1 的 tui、cli、gui、launch、个人覆盖、条件和执行声明。Python 保留旧覆盖，Rust 仅支持基础定义。迁移时增加 revision，kind 改为 application，原 kind 移到 interface。显式声明状态、协议和验证，重新审查 agent 和组合权限。v2 不直接合并 v1 覆盖。旧任意应用专用动作名不会自动获得执行器。使用新版桥接示例替换旧绑定。旧多动作表单见[兼容夹具](fixtures/legacy-compressor.abm)。
