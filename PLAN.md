# fx → Blood 功能迁移：规划与施工文档

一份文档两用：前半是规划和已定决策，后半是照着开工的施工步骤。
源规格：/Users/admin/Project/Zig/fx（Zig 版，commit 9c8d489bab，版本 0.0.17）。
目标仓库：本仓库 blood-code（github.com/tt67wq/blood-code）。工具链：blood 0.0.23。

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

- **Blood pre-alpha**：1.0 前不保兼容。workspace.blood 锁 toolchain（当前 0.0.23），升级单独排期并 blood pkg update 对齐 pin。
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

## 7. 里程碑台账（全部完成，详情见 git log 与 .agents/tasks/）

| 里程碑 | 交付 | 测试 |
|---|---|---|
| M0–M3 | spike→对话→codemode 全链路→resume/compaction | 3→78 |
| M4–M5 | 引擎抽取/inline 泵/covers 收紧/busy 键盘泵 | 110→118 |
| T-16..T-30 | VT 纯终端（弃全屏）、中文退格、状态行、轮数上限、防失控、T-22..T-26 中断、T-27 slash、T-28 补全、T-29/30 skill | 195 |

T-31..T-45（全绿，当前 278）：
- T-31/32 `/skills` 补全 + 启用；T-33/34 codemode PI 风格/左竖线卡片；T-35 流式 Markdown（MarkdownStream）
- T-36 `/skills` 注入落盘（covered_seq=0）；T-37 压缩预算读 settings；T-38 SSE usage 实测；T-39 `/copy`（pbcopy/xclip）
- T-40 退出打 `Continue session with: blood-code --resume <id>`；T-41 输入历史 Up/Down（raw）；T-43 Cmd+V/`/paste` 图片粘贴（multipart image_url + session images + resume 还原）；T-45（T-44+ISSUE-2）user cyan / assistant dim 前缀 + resume prefill 走 MarkdownStream
- T-47 `/rename <title>` + 首条有效 user 回合自动命名（首行/≤8 词/≤240B UTF-8 截断）+ `$REX_BLOCK` 非空才 `rex session rename` + OSC 2 终端标题（退出清空），307 测试绿
- T-46 rex 状态上报（OSC 7501：working/done/error/idle + 退出 clear，仅 tty；`vt/program_status.blood` Reporter 去重）；rex `program_status` 实测识别 app=blood-code
- T-48 图片路径提升（提交时文本里的图片路径 token → 附件 + 文本替换 `[image #N]`；`/image <path>` / `/img`；已知 slash 命令优先）；rex Cmd+V 的 rex-clipboard-*.png 路径走此路径；320 测试绿
- T-49 `/resume [number|id]`：列当前路径（workspace=cwd）会话编号列表 → 输编号/id 进程内切换（重建 messages/log/turn）；新会话 workspace 记启动 cwd；`/resume <n|id>` 直切；331 测试绿
- T-50 图片路径提升边界：扩展名后紧贴全角标点/中文/ASCII 句尾标点（`.` 除外）时路径在此结束（fx 只认 ASCII，我们补边界）；336 测试绿
- T-47 fix：命名目标改当前 rex tab（`rex window rename`，不再改 session label）；rex spawn 只在真实 `vt_run`（`VtContext.rex_tab=true`）——测试/库调用继承 `REX_BLOCK` 也不再改所在终端标签（“渲染我”事故）；337 测试绿
- T-51 输入栏多行：raw 编辑器支持 Shift+Enter（kitty CSI-u/modifyOtherKeys）与 Ctrl+J（legacy LF/kitty）插换行、Enter 仍提交；多行重绘/清块/宽字符光标；多行文本按普通消息走引擎（slash 仅单行）；351 测试绿
- T-52 `/editor`：slash 命令开 `$EDITOR`（回退 `vi`，空白切 argv），临时退 raw/cooked 给编辑器，读回去尾一个换行填入多行输入栏（不自动提交，可再编辑/Enter 提交）；空文件/失败不改输入；361 测试绿
- T-53 minor 清理：`consume_ahead` 多批 type-ahead（中断批丢弃该批及后）；双 raw 循环体保持两份 + 镜像声明注释；硬路径 400 归因按错误体关键词区分（普通坏请求不声称 overflow，空体/溢出保持）；371 测试绿
- T-55 VT 多轮上下文：`run_turn` 收尾把最终 assistant 文本 push 进 messages（与落盘帧一一对应，空串/取消/硬路径也 push），修复 VT 每轮 `out.messages` 丢上轮答案导致模型只看到 user 堆叠；374 测试绿 + PTY 两轮回归（第 2 轮请求含上轮 assistant 回复）
- T-54 长行折行 + 多行提示符重绘：`enter_seq` 恢复终端 autowrap（`?7h`，去掉 `?7l`），长行由终端自然折行；提示符块渲染几何（块顶/折行/变矮残留/提交清块，两个 raw 循环 + `redraw_prompt` 统一）；386 测试绿 + pyte PTY（100 列长回复显示「结尾」；`a`+Ctrl+J+`bc` 块不叠加、提交清块、内容 `a\nbc`）
- T-56 Markdown 渲染升级：标题分级（H1 粗+下划线蓝 / H2 蓝 / H3 粗）、无序/有序/缩进列表、`│` 引用、`───` 分隔线、行内 code 深底亮字、围栏卡片（`╭─ lang` + `│` rail + `╰` + 注释/字符串/数字/关键字高亮）、OSC 8 超链接、box 表格（CJK 列宽 + 左/右/居中）；393 测试绿 + pyte PTY 复核
- 测试卫生：T-55 两轮测试改用标准 `fake_gateway` + `out.messages` 断言（去掉记录版服务器，消除并发抖动）；重复测试端口 39823→39827、39951→39956；全量连跑 6 次稳定
收官门：取消（2026-12-28 用户决定不做双版本对照转正）。
wave-2 候选：取消（用户决定不做；blobs 外置仍另立为下面的 B 项，JSONL 归档/fx 31% 对齐/网关 /models 不再做）。
bug（closed）：ISSUE-2 resume 回放历史时 Markdown 渲染丢失（T-45 修：prefill 走 MarkdownStream）。

提示词骨架（已实现于 cli/prompt.blood，五段：身份/唯一工具 codemode/沙箱规则/行为纪律/回复格式）。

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

功能 plan（待排期）：
- [x] 完善 README ✅（T-62）：仓库根 `README.md`（简介/特性/构建/配置/用法/交互/slash 命令/结构/红线）：简介/定位（fx→Blood 功能迁移）、安装与构建（blood 0.0.23、make build）、配置（`~/.blood-code/settings.json`，可从 `~/.fx/settings.json` 拷贝）、用法（VT 交互、`/help` 斜杠命令、`--resume <id>` / `--list`、单轮非交互）、特性一览（codemode Lua 沙箱、会话 JSONL/crc32c、压缩、图片粘贴、skills、外观）、测试（`make test` / `check` / `lint`）、目录结构、已知限制与红线（个人自用、无权限门、TLS unaudited）
- [x] 输入栏 suggestion（参考 fx `prompt_suggestions` ghost-text；**T-63 ✅ 合并 379ccde**，461 测试绿）：
      配置 settings `prompt_suggestions.model`（未设=关闭）；回合正常结束 + 输入栏空 + VT 交互时，
      取上轮 assistant 回复尾部（≤8000B）后台请求该模型（≤64 tokens、20s 超时，提示词照 fx）：
      用户口吻/同语言/一句话/纯文本，无合适回 `NONE`；sanitize（首行、去引号、≤200B、NONE→无）。
      空输入栏内 dim ghost text 显示；Tab 接受填入（不提交）；键入隐藏、清空恢复；新回合丢弃并取消 in-flight；失败静默。
      参考 fx：`src/core/session/prompt_suggestion.zig`、`app_session_runtime.zig`（maybeStart/pollPromptSuggestion）、
      `input/editor_state.zig`（suggestionText）、`app_input_runtime.zig`（acceptPromptSuggestion）。

- [x] T-64 用户消息一眼定位（✅ 合并 768ce37，473 测试绿；PTY rail/you #N/OSC133 验证通过；Rex 动作待用户开 Remote Control 后实测跳转）：① 用户消息每物理行左侧 cyan 色条 `▌` + 反色 ` you #N ` 徽标（多行/折行续行都有条）；③ 编号从 1 递增、resume 续号；② 首行发 OSC 133 A/B（BEL）让 Rex/Ghostty `client.prompt.next/previous` 在自己的消息间跳（不发 1337 SetMark）；plain 零 SGR 保留结构字符与 OSC 133

- [ ] session slim（参考 fx `fx session slim <id>`，ISSUE-77 plan A；待排期，未派发）：
      **把已压缩的会话瘦身成新会话**（生成新 id；源会话不动、仍可正常 resume/删除）；只保留最新 `context_checkpoint` 的摘要 + 该 checkpoint `covers_through_seq` 之后的尾段帧，旧前缀帧全部丢弃。
      参考 fx：`src/core/session_manager/session.zig`（openSlim / findSlimPoint / findSlimTurnStart / slimWriteLine / blob 闭包硬链接）、`api.zig`（Manager.openSlim）、`session/session_adapter.zig`（slim + 磁盘大小统计）、`cli/cli_surface.zig`（runSessionSlim）、`output_contracts.zig`（SessionSlimSnapshot）。fx 入口为 `fx session slim <id> [--json]`，输出 `copied/history_turns/size_bytes/resume`；无 compacted → `NoCompaction` 报错，不产生文件。
      适配 blood-code（差异：无 turn_started/child/settings-blob/codemode_store，无压缩后自动 slim）：① 切点 = 日志最新 `context_checkpoint`（记其 `covers_through_seq=C`、summary）；② 新 log = `session_created`（新 id、原 workspace）+ 最新 checkpoint（重发时 `covers_through_seq=0` 表示摘要照用、尾段按序重放）+ 原 seq > C 且非 checkpoint 的帧按原顺序重编号（保留原 `turn`，下一轮 turn = max+1）；③ 只复制被保留帧引用的 `images/*` 侧文件（未引用丢）；缺失引用/坏 CRC → 报错不发布；④ 新会话先写临时目录再原子改名，失败零残留；副本 CRC 全有效、`--list` 可见、`--resume` 后历史与源 `summary + 尾段` 一致且可继续对话；⑤ CLI 入口按现有 flag 风格立契约（建议 `blood-code --slim <id>`，输出 copied / history_turns / size_bytes -> / resume 三到四行；不做 fx 的 --json）；无 checkpoint → 非零退出并提示先 `/compact`，零残留。
      测试点：有 checkpoint 的会话 slim 后源字节 < 新字节、源不变且可 resume、副本 `history_from` 与源等价（含工具轮/多代 checkpoint 只取最新）、resume 续聊 turn 号接续；无 checkpoint 拒绝且零残留；被保留图片复制、未引用图片不复制；坏日志/缺失摘要/缺失图片拒绝不发布；`--list` 含新 id；源 `--resume` 不受影响。
      非目标：不自动删源（节省 SSD 再配合 JSONL 治理/手动删旧）；不替代压缩策略（A-D 仍是压缩本身升级）。

- [ ] 清理冗余 `--tui` flag（小，待排期，未派发）：VT 纯终端已是唯一交互模式，无参 `blood-code` 和 `--resume <id>`（不带消息）本来就进 VT 交互，`--tui` 只是历史别名。① `cli/resume.blood` parse_mode 删 `--tui` 分支（按 unknown flag 拒绝）；② `cli/main.blood` usage 文案删 `--tui`；③ Makefile `tui` 目标去掉命令里的 `--tui`（目标名可留）；④ `cli/vt_tests.blood` 的 `--tui` 解析断言改为拒绝（或删冗余用例）；⑤ 中英文 README 用法删 `blood-code --tui` / `--tui --resume <id>` 两行，`--resume <id>` 注释写清“续会话进 VT 交互（预填历史）”。行为不变（无参仍交互）；旧脚本带 `--tui` 会报 unknown flag（个人自用可接受）。

- [ ] 默认 effort 读 settings（小，待排期，未派发）：`~/.blood-code/settings.json` 顶层 `effort`（当前配置 `high`，模型 `dewu/deepseek-v4.1-flash` 的 `reasoning_efforts` 为 `high → high`）目前被 `config.load()` 忽略，只认 `--effort <level>` flag，所以默认 `Settings.effort=""`（wire 不带 `reasoning_effort`，`/status` 显示 `effort: (unset)`）。改法：无 `--effort` 时读顶层 `effort` 并按 `reasoning_efforts` 映射（缺失/未映射/类型不对 → 忽略为 `""`，按 fx 宽松口径；`--effort` 优先；交互 `/effort <level>` 仍只改当前进程内存，不回写 settings）；落点 `config/main.blood:97-102`；补 config 测试（顶层 effort 生效、`--effort` 覆盖、非法/缺映射回退空）并确认 e2e 请求体带上映射后的 `reasoning_effort`；不改 `/status`、`/effort` 现有输出语义（除非测试需覆盖默认 high）。

- [ ] turn 执行中输入栏可继续输入/排队指令（待排期，未派发）：现状 raw 回合中 `keyboard_pump`（`cli/vt.blood:2451`）只把按键塞进 `ahead`（除 Ctrl-C/Ctrl-D/ESC），屏幕不显示输入栏、不可编辑，turn 结束才由 `consume_ahead` 喂回编辑器；用户无法在模型跑工具/流式输出时看到并修改下一句。需求：turn 进行中输入栏仍可见并可正常编辑（输入/退格、中文、多行 Shift+Enter/Ctrl+J；Tab slash 补全与 ghost suggestion 可在 busy 期禁用），且与流式正文/spinner/工具卡并行输出互不覆盖、不污染 scrollback；Enter 提交的指令进入“排队指令”：首选在当前 turn 每次模型请求前 drain，按序作为新的 user 消息追加进 `messages` 并落 user 帧（保持 covered_seq/历史/resume 对齐，模型在下一 round 立刻看到）；若当前 turn 在 drain 前已结束/被取消，排队文本不丢，自动转为下一 turn 提交（或回填输入栏，契约定）；多行/多条排队按提交顺序；Ctrl-C/Ctrl-D/ESC 仍优先按现有语义中断当前 turn（draft/排队内容的处理写进契约）。避免双线程抢 Stdio/Editor（现有泵线程 vs 主线程渲染）：需单一渲染权或事件通道协调。落点：`cli/vt.blood`（keyboard_pump/run_turn_held/vt_turn/raw 主循环/Editor）、`cli/engine.blood`（run_rounds 每轮 drain 队列、user 帧落盘时机）、`compactor` 对齐；测试点：慢流式/工具执行期键入可见并可编辑、Enter 后 fake 网关能看到插在当前 turn 的下一 round 请求里、排队帧 seq/covered_seq 与 resume 一致、turn 提前结束或取消时排队不丢、spinner/正文不擦输入栏、中文退格/多行、Ctrl-C/D 回归；cooked fallback 可沿用现有 type-ahead 降级。

- [x] 修 codemode `glob_files` 的 UTF-8 崩溃（P0 bug，已修）：用户截图 crash `blood trap: utf8_boundary in bridge:bridge.seg_match at bridge/main.blood:224`，发生在 codemode 调 `glob_files` 扫 `/Users/admin/Project/AI/qimen` 的 `**/*.json` / `**/*.md` 时（目录/文件名含中文等非 ASCII）。根因：`bridge/main.blood:214-239` 的 `seg_match` 注释称 byte-wise safe 但实际用 `pat[pi..pi+1] == s[si..si+1]` 字符串切片逐字节扫；`*` 回溯 `mark += 1` / `si = mark` 会推进到多字节 UTF-8 字符的续字节，下次 `s[si..si+1]` 触发 utf8_boundary trap；非 ASCII 模式字符串的 `pat[pi..pi+1]` 同样会 trap。修复：改用纯字节比较（`s.byte(si)` / `pat.byte(pi)`，`*` 比 42，或 `std.bytes` 视图），不再按 1 字节切 str；测试补含中文/emoji 路径与文件名的 glob（`**/*.md` 扫 `中文目录/说明.md`、`*.json`、模式段含中文），断言不 panic 且匹配正确；落点 `bridge/main.blood:198-239`（path_match/seg_match），排查同文件其它逐字节切片字符串的 helper。

上下文压缩升级（借鉴 billion-context 机制；待排期，未派发；不改 80% 触发与 40% 保留口径 ≈ 51K ≈ 其 ~50K 工作区）：
- [x] A（P0，小）摘要质量：`summarize_prompt` 结构化模板（任务目标/已定决策/关键事实与路径/未完成事项/关键错误与修复；保留精确标识符与路径）+ 摘要长度上限（参考其摘要中位数 185 token）；首条 user 消息固定保留不压进摘要。落点 `compactor/main.blood:73,115`、`cli/engine.blood:368`
- [ ] B（P0，中）大工具结果外置（CCR 思路）+ 会话存储内容寻址 blob（CAS，参考 fx `blobs/` 硬链接去重；待排期，未派发）：
      ① 内容寻址共享存储：大对象按 BLAKE3 哈希存 `~/.blood-code/blobs/<blake3-hex>`（复用现有 `std.hash.Blake3`）；写入先临时文件再原子 rename，同哈希已存在则直接复用，不覆盖/不改写（immutable）；跨会话同内容只存一份（对应 fx 35MiB 会话共享后仅增 1.7MiB 的收益）。
      ② 外置规则：单个 `tool_result` 内容 > 12–16KB（施工契约定死阈值，按 UTF-8 字符边界取头部预览，例如前 2KB）→ 全文写 blob，发请求/重建消息里只留“头部预览 + blob 路径 + 总字节数”，模型需要细节用已有 `read_file`/`run_command` 读回；阈值以下原样不动。
      ③ 日志仍是唯一真相且只追加：`log.jsonl` 原始 tool_result 帧继续保留全文（CRC/审计不变）；发请求与 resume 的 `history_from` 走同一截断/替换纯函数，避免 resume 后消息重新变大；resume 时若 blob 缺失可回退日志原始全文（不丢数据，打 warning）；旧会话无 blob 兼容。
      ④ session slim 联动：CAS 为全局共享目录，slim 新会话不复制 blob 文件，保留引用即可；不自动删源、也不自动 GC 未引用 blob（GC 留到需要时，红线=日志只追加、派生物可重建）。
      测试点：超阈值 tool_result 落 blob 且消息为预览+路径；同内容两会话只产生一个 blob 文件（去重）；阈值以下不落 blob；发请求与 resume 替换结果完全一致；缺失 blob 回退原文；中文截断不破 UTF-8；旧日志/无 blob 会话正常 resume。
- [ ] C（P0，中）摘要块化 + 多代折叠：session checkpoint 扩成摘要块列表（或新增块帧；保留 `covered_seq` 语义，兼容旧会话；`session/main.blood:114`、`cli/engine.blood:380-430`）；每次只折叠新增区间，旧块不重写；system+旧块构成稳定前缀（prompt cache 更友好）；块过多/过大时把最旧几块折成高层块
- [~] D（P1，小到中）可恢复 + 可观测：块头带 `id + 覆盖 seq 区间`；`/expand <块id|关键词>` 从 `~/.blood-code/sessions/v2/<id>/log.jsonl` 取原始帧、按 token 上限截断后重注入（单次上限 + 块数上限防膨胀）；`/context`（或并入 `/status`）显示 system / 各摘要块 / 最近原文 / 工具结果占用；模型可直接 codemode `grep_files`/`run_command` 搜日志，不加新工具协议。**已落 `/context`**（cli/vt.blood `context_breakdown`/`context_lines`，`cli/slash.blood` 加 `/context` 命令/帮助/补全；tests：cli/slash_tests 与 cli/vt_tests）；`/expand` 与块头 id/seq 仍待做（依赖 C 的块化）
- 不搬（记录）：MITM 代理与 20+ 客户端适配、SQLite/MySQL 会话仓储、四个顶层工具（破坏 codemode 唯一工具）、模型主动 nudge 压缩（先不做）、多代 LSM 全量实现（先块化后按需高层折叠）；MIT 代码若照抄需评估署名条款

VT 外观升级（外貌协会全量；T-56..T-60 全部完成）：
- T-56 Markdown ✅（393 测试绿）
- T-57 静态 chrome ✅（fec51fc）：256 色语义板、两行 dim header、状态行 `ctx ▰▰▱▱▱ 3.4k/128k (3%) · compact@128k`+阈值色、`📎 #N` 图片徽标、回合前空行+实时 `blood-code:` 前缀、`❯` 提示符+空输入 placeholder、`↻/⚠` 系统行、工具卡自适应宽 40..72+状态色；406 测试绿 + pyte PTY 复核
- T-58 留白 ✅（a054243）：所有输出左右各 2 列 gutter + ANSI 感知软件折行（SGR 断行重开、OSC8 跨行、CJK 不劈半）；prompt/placeholder 几何按 usable=cols-4；418 测试绿 + pyte PTY 复核（长段 3 物理行全部缩进、右缘留白）
- T-59 动态反馈 ✅（bbb0873）：`⋯ thinking` 标签 + 最多 3 行斜体预览 + `… 已折叠 N 行思考`；等待期 spinner（braille 帧 120ms + `0.4s` 计时，并入键盘泵，首输出前/回合尾原子停+清行）；425 测试绿 + pyte PTY 复核
- T-60 NO_COLOR + 主题探测 ✅（eb9122d）：`vt.Theme` dark/light/plain 贯穿 status/事件卡/prefill/markdown/prompt/thinking/spinner；优先级 NO_COLOR > BLOOD_CODE_THEME > COLORFGBG > 默认 dark；raw 首绘前 OSC 11 探测（150ms 上限，回复字节剥离回填键入）；433 测试绿 + pyte PTY 复核（dark / NO_COLOR 零 SGR / 模拟浅底回复切 light）
- T-61 hotfix ✅（用户报 panic `18f55b2e256e77a8`）：markdown `highlight()` 非 ASCII 兜底按整 UTF-8 字符推进（CJK/emoji 围栏不再 utf8_boundary），396 测试绿

活页（未做，2026-12-28 已取消）：~~双版本同任务集对照 → 转正~~、~~超长 JSONL 治理（zstd 归档）~~——用户决定不做了。

- [ ] 终端宽表格排版挤成一列（VT 外观/输出排版，待排期）：用户贴图：blood-code 的 VT 输出里 Markdown 表格未按可用宽度排，单元格被折成一字一行（`C|完|成|后|紧|跟|着|做|。|` 竖排）、列间只剩 `|`，宽表撑出右缘。根因候选：`vt.wrap_margined`/`wrap_user`（vt/main.blood:838/960）对含 `|` 的行等宽硬折行、逐字节断，未避让表格行；或 `vt/markdown.blood` 表格分支未按终端列数算列宽。修复方向：表格行按列切（按 `|` 分组、按 CJK 宽度预算列宽，超宽列在单元格内折行而非整行硬断），窄终端退化为「键: 值」列表；补中文宽表渲染测试 + pyte PTY 复核（不撑破右缘、单元格不单字成行）；落点 vt 折行 + markdown 表格分支，先定位是折行还是渲染。
