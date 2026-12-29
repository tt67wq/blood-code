# fx → Blood 功能迁移：规划与施工文档

源规格：/Users/admin/Project/Zig/fx（Zig 版，commit 9c8d489bab，版本 0.0.17）。
目标仓库：本仓库 blood-code（github.com/tt67wq/blood-code）。工具链：blood 0.0.26。

## 1. 定性：功能迁移，不是源码翻译

Zig 版 fx 只当**行为规格**用：跑它、抓输入输出、录会话样本，做成回放夹具。
Blood 版按 Blood 的习惯重新设计，模块划分、类型、行数都不与 Zig 版对应。

保真契约（只有这四样）：session 磁盘格式（自家 v2 JSONL，crc32c；**不读 fx 旧会话**）、
网关线上协议（SSE/chat completions）、CLI 参数与交互行为、工具语义（输入输出）。
不保真：内部模块划分、并发结构、测试代码、代码行数。

## 2. 已定决策

1. **不做 permissions**：full access 直跑；要加回时工具执行入口是唯一插入点。
2. **不做 MCP**；capability_search 一并省掉。**不做 fx ask**：澄清用回复文本。**不做回复语言校验**：靠提示词。
3. **codemode 只砍 QuickJS，保留 Lua**（vendor/lua FFI）；模型工具面只有 `codemode`，7 个内置工具全是沙箱内 tools.* 桥，协议层只一种 tool_call。
4. **HTTPS 用 pkg/http.tls**：unaudited，个人使用风险接受。
5. **功能迁移**：Zig 源码不逐行读，只当行为规格（见 §1）。
6. **配置根 `~/.blood-code`**：settings 沿用 fx schema（首次从 ~/.fx 拷贝）；夹具从 ~/.fx 取。
7. **不兼容 fx session 历史**：resume 只读自家 v2 JSONL，字段可演进。

## 3. 形态与包选型

CLI 入口 → agent 循环（cli/engine.blood，TurnEvent 五形态+Thinking）→ gateway（pkg/http+SSE）；
codemode 唯一模型工具（vendor/lua FFI）→ tools.* 桥 7 工具；session v2 JSONL crc32c 封帧；
VT 纯终端交互（无参/make tui；全屏 TUI 代码已物理删除 @1cd1012）。配置 ~/.blood-code/settings.json（fx schema）。
现成包：http+http.tls（HTTPS/SSE）、tui+terminal+ansi（输入解码/编辑器）、std.sys.Process、
walk/fuzzy/diff/regex/syntax/md 按需。compactor/profiles/recovery 并入相邻模块不单独建包。

## 4. 风险与红线

- **Blood pre-alpha**：1.0 前不保兼容。workspace.blood 锁 toolchain（当前 0.0.26），升级单独排期并 blood pkg update 对齐 pin。
- **并发重新设计**：Blood 无隐藏引用计数，Channel/Shared 是显式线性类型，不能照抄 Zig 线程结构（Zig 版 63 个文件用线程共享）。
- **行为遗漏**：夹具没覆盖的边角行为会丢。自用中发现缺啥补啥，不追求一次覆盖。
- **会话数据**：写路径先过回放测试再上线；起步只读旧格式。
- **HashDoS**：来自模型/网络的键用 std.SecureMap，不用 Map/Set。
- **无权限门**：模型可直跑任意命令，个人机自担。

## 5. 施工总则

- 每个里程碑交付一个能用的功能；验收 = `blood test` 通过 + 行为夹具对照。
- 完工门：`blood check` + `blood test` + `blood lint` + `blood build` 全过。
- 测试先行：先写夹具和 `*_tests.blood` 断言，再写实现。
- 新库先 `blood pkg add <name>`，再 `blood map '<name>.*' --docs` 读 API，不凭记忆写。
- FFI 依赖要 `Dep { allow_ffi: true }`；回调列入 `allow_callbacks`。
- 卡住看 `blood guide effects`（needs/fails/provide）和 `blood guide ffi`。

## 6. 仓库结构

```
blood-code/
  PLAN.md  fixtures/  Makefile  bin/(gitignore)
  blood-code/            # workspace（workspace.blood 锁 toolchain + grants）
    lua/ config/ gateway/ session/ compactor/ bridge/
    cli/                 # main/engine/vt/resume/prompt/loop
    vt/                  # VT 纯终端面（LineState grapheme 编辑器/status_line/事件渲染）
    spike_http/ spike_tui/   # M0 探路存档
```

## 7. 里程碑台账

M0–M5 + T-16..T-65 全部完成（详情见 git log 与 .agents/tasks/）；当前全量 495 测试绿，blood 0.0.26。
已完成项见第 8 节末尾留档。

## 8. 速查与活页

技术要点（踩坑沉淀，写代码前先看）：
- Lua FFI：lua_pcall→lua_pcallk(L,n,r,f,0,NULL)；luaL_newstate 作分配器
- http：http.tls 独立 add；SSE 走 HttpStream.open+next_sse；本地明文网关要 StreamConfig{allow_http,allow_private_ips}；SSE 尾块 choices 可能为空（usage）
- tui：包要 ffi: Ffi {}；main 提供 Host/Libc/ExitCleanup/terminal.HostSys/TermWakeCtlSys；测试用 tui.TestApp
- Blood 语法：Option<T>；无 as 用 .to_u64()；! 非 not；try { expr? } catch { _ => ... }；${...} 内不转义引号；切片 s[a..b]（view 要 .clone()）
- 测试：内存盘 provide { std.sim.SimDisk(), std.sys.SimFs, ... }；写文件走 std.sys.Fs.write_all；TempDir path() 无 ?；assert 不支持消息参数
- 磁盘格式测试覆盖平铺+嵌套 JSON（ISSUE-1）；seal 入参=不含顶层闭括号的前缀；worker 自报校验不可信，conductor 独立复核
- **CRC 复核**：`payload_crc`=std.hash.crc32c（session/main.blood:4），`seal` 补唯一 `}`（:13）。整行 = `<payload>,"crc":"<8位小写hex>"}`；`i=line.rfind(b',"crc"')` → crc32c(line[:i])（不加 `}`）比 `int(j['crc'],16)`；禁止 json.dumps 重序列化；帧类型字段是顶层 `type` 非 `item_type`
- **Channel/Sink 线性契约（T-24）**：Sink 进 fork 必须在 job 内 `ch.sink()`；泵收尾用 `sink.release()` 非 `close()`（close 后 `into_vec` 掉尾字节）；`try_send` 的结果必须 match；join 泵之后再 `into_vec` 排干
- **假网关 cancel 坑（T-21）**：`Net.accept_nonblocking` 不查 cancel token；cancel 后 `Net.connect` poke 一下 listener 再 join；replies 末尾加 done 哨兵
- **Blood 闭包传参坑（T-22）**：多行块闭包 `{ x => { ... } }` 后不能再跟实参；捕获闭包不能 let 绑定；cancel 参数放闭包形参之前
- 测量教训：宽字符行比对以 raw 字节为权威；termios 恢复以子进程内 stty 为权威；流式判定用内容 hash 采样 + 长任务 ≥1.5s 窗
- codemode 预算头是 Lua `-- @options:`；macOS 无 timeout 命令（python subprocess 包超时）
- `rex window ls --json` 字段是 `label`；skill 发现只认 4 根（.claude/.agents skills）

### 未完成（按性价比排序，2026-12-29）

1. 终端宽表格排版（S，低风险，先做）
2. B 大工具结果外置 + CAS blob（M+，收益最大，单独 sprint）
3. D 剩余 /expand + 块头 id/seq（M，依赖 C）
4. C 摘要块化 + 多代折叠（M+，D 的前置）
5. turn 执行中输入栏可编辑/排队（M+，并发最难）
6. session slim（M，放最后，等 B 的全局 blob 目录更简单）
7. 行内代码高亮太黑 + settings.theme（S，低风险）

#### 1. 终端宽表格排版（S，低风险）

✅ 已落：T-69/T-71（merge `e72b4a7`，pass `sha=e6dc299`；508 测试绿）——显式 `Line.table` + 超宽仍折 + 窄屏 header-only/key:value fallback；`fit_widths` 水填平 + 最小列宽 4。

- [ ] 终端宽表格排版挤成一列（VT 外观/输出排版，待排期）：用户贴图：blood-code 的 VT 输出里 Markdown 表格未按可用宽度排，单元格被折成一字一行（`C|完|成|后|紧|跟|着|做|。|` 竖排）、列间只剩 `|`，宽表撑出右缘。根因候选：`vt.wrap_margined`/`wrap_user`（vt/main.blood:838/960）对含 `|` 的行等宽硬折行、逐字节断，未避让表格行；或 `vt/markdown.blood` 表格分支未按终端列数算列宽。修复方向：表格行按列切（按 `|` 分组、按 CJK 宽度预算列宽，超宽列在单元格内折行而非整行硬断），窄终端退化为「键: 值」列表；补中文宽表渲染测试 + pyte PTY 复核（不撑破右缘、单元格不单字成行）；落点 vt 折行 + markdown 表格分支，先定位是折行还是渲染。

#### 2. B：大工具结果外置 + CAS blob（M+）

- [ ] B（P0，中）大工具结果外置（CCR 思路）+ 会话存储内容寻址 blob（CAS，参考 fx `blobs/` 硬链接去重；待排期，未派发）：
      ① 内容寻址共享存储：大对象按 BLAKE3 哈希存 `~/.blood-code/blobs/<blake3-hex>`（复用现有 `std.hash.Blake3`）；写入先临时文件再原子 rename，同哈希已存在则直接复用，不覆盖/不改写（immutable）；跨会话同内容只存一份（对应 fx 35MiB 会话共享后仅增 1.7MiB 的收益）。
      ② 外置规则：单个 `tool_result` 内容 > 12–16KB（施工契约定死阈值，按 UTF-8 字符边界取头部预览，例如前 2KB）→ 全文写 blob，发请求/重建消息里只留“头部预览 + blob 路径 + 总字节数”，模型需要细节用已有 `read_file`/`run_command` 读回；阈值以下原样不动。
      ③ 日志仍是唯一真相且只追加：`log.jsonl` 原始 tool_result 帧继续保留全文（CRC/审计不变）；发请求与 resume 的 `history_from` 走同一截断/替换纯函数，避免 resume 后消息重新变大；resume 时若 blob 缺失可回退日志原始全文（不丢数据，打 warning）；旧会话无 blob 兼容。
      ④ session slim 联动：CAS 为全局共享目录，slim 新会话不复制 blob 文件，保留引用即可；不自动删源、也不自动 GC 未引用 blob（GC 留到需要时，红线=日志只追加、派生物可重建）。
      测试点：超阈值 tool_result 落 blob 且消息为预览+路径；同内容两会话只产生一个 blob 文件（去重）；阈值以下不落 blob；发请求与 resume 替换结果完全一致；缺失 blob 回退原文；中文截断不破 UTF-8；旧日志/无 blob 会话正常 resume。

#### 3. D 剩余：/expand + 块头 id/seq（M）

- [~] D（P1，小到中）可恢复 + 可观测：块头带 `id + 覆盖 seq 区间`；`/expand <块id|关键词>` 从 `~/.blood-code/sessions/v2/<id>/log.jsonl` 取原始帧、按 token 上限截断后重注入（单次上限 + 块数上限防膨胀）；`/context`（或并入 `/status`）显示 system / 各摘要块 / 最近原文 / 工具结果占用；模型可直接 codemode `grep_files`/`run_command` 搜日志，不加新工具协议。**已落 `/context`**（cli/vt.blood `context_breakdown`/`context_lines`，`cli/slash.blood` 加 `/context` 命令/帮助/补全；tests：cli/slash_tests 与 cli/vt_tests）；`/expand` 与块头 id/seq 仍待做（依赖 C 的块化）

#### 4. C：摘要块化 + 多代折叠（M+）

- [ ] C（P0，中）摘要块化 + 多代折叠：session checkpoint 扩成摘要块列表（或新增块帧；保留 `covered_seq` 语义，兼容旧会话；`session/main.blood:114`、`cli/engine.blood:380-430`）；每次只折叠新增区间，旧块不重写；system+旧块构成稳定前缀（prompt cache 更友好）；块过多/过大时把最旧几块折成高层块

#### 5. turn 执行中输入栏可编辑/排队指令（M+）

- [ ] turn 执行中输入栏可继续输入/排队指令（待排期，未派发）：现状 raw 回合中 `keyboard_pump`（`cli/vt.blood:2451`）只把按键塞进 `ahead`（除 Ctrl-C/Ctrl-D/ESC），屏幕不显示输入栏、不可编辑，turn 结束才由 `consume_ahead` 喂回编辑器；用户无法在模型跑工具/流式输出时看到并修改下一句。需求：turn 进行中输入栏仍可见并可正常编辑（输入/退格、中文、多行 Shift+Enter/Ctrl+J；Tab slash 补全与 ghost suggestion 可在 busy 期禁用），且与流式正文/spinner/工具卡并行输出互不覆盖、不污染 scrollback；Enter 提交的指令进入“排队指令”：首选在当前 turn 每次模型请求前 drain，按序作为新的 user 消息追加进 `messages` 并落 user 帧（保持 covered_seq/历史/resume 对齐，模型在下一 round 立刻看到）；若当前 turn 在 drain 前已结束/被取消，排队文本不丢，自动转为下一 turn 提交（或回填输入栏，契约定）；多行/多条排队按提交顺序；Ctrl-C/Ctrl-D/ESC 仍优先按现有语义中断当前 turn（draft/排队内容的处理写进契约）。避免双线程抢 Stdio/Editor（现有泵线程 vs 主线程渲染）：需单一渲染权或事件通道协调。落点：`cli/vt.blood`（keyboard_pump/run_turn_held/vt_turn/raw 主循环/Editor）、`cli/engine.blood`（run_rounds 每轮 drain 队列、user 帧落盘时机）、`compactor` 对齐；测试点：慢流式/工具执行期键入可见并可编辑、Enter 后 fake 网关能看到插在当前 turn 的下一 round 请求里、排队帧 seq/covered_seq 与 resume 一致、turn 提前结束或取消时排队不丢、spinner/正文不擦输入栏、中文退格/多行、Ctrl-C/D 回归；cooked fallback 可沿用现有 type-ahead 降级。

#### 6. session slim（M）

- [ ] session slim（参考 fx `fx session slim <id>`，ISSUE-77 plan A；待排期，未派发）：
      **把已压缩的会话瘦身成新会话**（生成新 id；源会话不动、仍可正常 resume/删除）；只保留最新 `context_checkpoint` 的摘要 + 该 checkpoint `covers_through_seq` 之后的尾段帧，旧前缀帧全部丢弃。
      参考 fx：`src/core/session_manager/session.zig`（openSlim / findSlimPoint / findSlimTurnStart / slimWriteLine / blob 闭包硬链接）、`api.zig`（Manager.openSlim）、`session/session_adapter.zig`（slim + 磁盘大小统计）、`cli/cli_surface.zig`（runSessionSlim）、`output_contracts.zig`（SessionSlimSnapshot）。fx 入口为 `fx session slim <id> [--json]`，输出 `copied/history_turns/size_bytes/resume`；无 compacted → `NoCompaction` 报错，不产生文件。
      适配 blood-code（差异：无 turn_started/child/settings-blob/codemode_store，无压缩后自动 slim）：① 切点 = 日志最新 `context_checkpoint`（记其 `covers_through_seq=C`、summary）；② 新 log = `session_created`（新 id、原 workspace）+ 最新 checkpoint（重发时 `covers_through_seq=0` 表示摘要照用、尾段按序重放）+ 原 seq > C 且非 checkpoint 的帧按原顺序重编号（保留原 `turn`，下一轮 turn = max+1）；③ 只复制被保留帧引用的 `images/*` 侧文件（未引用丢）；缺失引用/坏 CRC → 报错不发布；④ 新会话先写临时目录再原子改名，失败零残留；副本 CRC 全有效、`--list` 可见、`--resume` 后历史与源 `summary + 尾段` 一致且可继续对话；⑤ CLI 入口按现有 flag 风格立契约（建议 `blood-code --slim <id>`，输出 copied / history_turns / size_bytes -> / resume 三到四行；不做 fx 的 --json）；无 checkpoint → 非零退出并提示先 `/compact`，零残留。
      测试点：有 checkpoint 的会话 slim 后源字节 < 新字节、源不变且可 resume、副本 `history_from` 与源等价（含工具轮/多代 checkpoint 只取最新）、resume 续聊 turn 号接续；无 checkpoint 拒绝且零残留；被保留图片复制、未引用图片不复制；坏日志/缺失摘要/缺失图片拒绝不发布；`--list` 含新 id；源 `--resume` 不受影响。
      非目标：不自动删源（节省 SSD 再配合 JSONL 治理/手动删旧）；不替代压缩策略（A-D 仍是压缩本身升级）。

#### 7. 行内代码高亮太黑 + theme 读取（S，低风险）

✅ 已对齐 fx theme（T-75 + T-77 + T-79，merge `0ba507e`；541 测试绿）：内置色板 = fx_dark/fx_light（code 纯前景无底色）；`theme: "fx-paper-light"` 等名字读 `~/.blood-code/themes/` → `~/.fx/themes/` 的 fx native JSON（hex→truecolor/256、sibling 变体交换、回退 builtin）；raw 探测加 CSI ?996n→?997;1n/2n（rex 只此应答），probe 前移到 banner/prefill 首绘前。

✅ 已落：T-73（merge `547c25e`，pass `sha=4843e89`；518 测试绿）——settings.theme 宽松读取 + 主题名含 light/dark 识别（NO_COLOR > BLOOD_CODE_THEME > settings.theme > COLORFGBG > dark），显式来源跳过 OSC 11 探测；浅底走 light（code=236/254 不再黑块）。

- [ ] 行内代码高亮黑黢黢（VT 外观，待排期，未派发）：用户贴图（浅底终端）里行内 `code` 是深灰底亮字块（`is_box_table_line` / `wrap_margined` / `line.table: bool` 等），与浅色背景反差过大。排查线索：截图配色等于 `Theme.dark().code`（`ESC[38;5;252;48;5;238m`，`vt/main.blood:630`）；用户 `~/.blood-code/settings.json` 的 `theme: "fx-paper-light"` 被忽略（`config.Settings` 无 theme 字段，`config/main.blood` 不读；主题只走 `NO_COLOR > BLOOD_CODE_THEME > COLORFGBG > OSC 11`，终端不答 OSC 11/探测失败就默认 dark，浅底终端落 dark 调色）。① 修主题来源：读 settings.theme（至少识别 light/dark/auto；`fx-paper-light` 这类含 light 的名字按 light，非法/未知→现有回退），显式主题优先于/兜底 OSC 11 猜测；② 调浅底行内 code 样式：不要深色块，改柔和浅灰底（如现 `Theme.light().code = 38;5;236;48;5;254`）或无底色深字/加粗，确保与 light 其它色协调且 gutter 不被底色污染；dark 保持高对比但可微调不刺眼；③ 测试：theme 选择单测（settings.theme / env / OSC11 fallback）、light/dark/NO_COLOR 行内 code ANSI 快照、PTY 浅底终端验证不再黑块；落点 `vt/main.blood` Theme.light/dark code + `cli/vt.blood` theme 初始化/probe + `config/main.blood`。

### 已取消（不再做）
双版本同任务集对照 → 转正；超长 JSONL 治理（zstd 归档）。

### 不搬（记录）
MITM 代理与 20+ 客户端适配、SQLite/MySQL 会话仓储、四个顶层工具（破坏 codemode 唯一工具）、模型主动 nudge 压缩（先不做）、多代 LSM 全量实现（先块化后按需高层折叠）；MIT 代码若照抄需评估署名条款。

### 已完成（留档，不再逐条展开）
- [x] A 摘要质量（结构化模板 + 首条 user 保留）
- [x] D 的 /context（分项占用）
- [x] glob_files UTF-8 崩溃（seg_match 字节化）
- [x] T-56..T-61 VT 外观；glob/README/ISSUE 等见 git log
