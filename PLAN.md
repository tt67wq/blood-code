# fx → Blood 功能迁移：规划与施工文档

一份文档两用：前半是规划和已定决策，后半是照着开工的施工步骤。
源规格：/Users/admin/Project/Zig/fx（Zig 版，commit 9c8d489bab，版本 0.0.17）。
目标仓库：本仓库 blood-code（github.com/tt67wq/blood-code）。工具链：blood 0.0.23。

## 1. 定性：功能迁移，不是源码翻译

Zig 版 fx 只当**行为规格**用：跑它、抓输入输出、录会话样本，做成回放夹具。
Blood 版按 Blood 的习惯重新设计，模块划分、类型、行数都不与 Zig 版对应。

保真契约（只有这四样）：

| 契约 | 原因 | 依据 |
|---|---|---|
| session 磁盘格式（blood-code 自己的 v2 JSONL） | 自家会话跨版本可读、崩溃不丢帧 | 沿用 fx v2 封帧设计（crc32c），但**不承诺读 fx 旧会话**（决策 10） |
| 网关线上协议（SSE、chat completions） | 对端是真实 API | src/gateway/chat_completions_protocol.zig、sse.zig |
| CLI 参数与交互行为 | 使用习惯不变 | src/main.zig |
| 工具语义（输入输出） | 模型看到的工具面要一致 | src/tools/ |

不保真：内部模块划分、并发结构、测试代码（借行为重写断言）、代码行数。

## 2. 已定决策（2026-12-26 确认）

1. **不做 permissions**：full access 直跑，不留权限接口。后续要加回，工具执行入口是唯一插入点。
2. **不做 MCP**：工具面只剩内置工具，capability_search 一并省掉。
3. **codemode 只砍 QuickJS，保留 Lua**：vendor/lua 的 C 源码走 FFI 照搬，宿主用 Blood 重写。
4. **HTTPS 直接用 pkg/http.tls**：官方标注 unaudited，个人使用、不上生产，风险接受。
5. **功能迁移**：见第 1 节，Zig 源码不逐行读，只按需查行为。
6. **不做 fx ask**：需要澄清直接在回复文本里问，不走结构化提问工具。
7. **codemode 是一等公民**：模型工具面只有 `codemode`（Lua 脚本），无可选开关。7 个内置工具全部作为沙箱内 tools.* 桥，不注册为独立模型工具；协议层只解析一种 tool_call；宿主侧执行入口唯一。
8. **不做回复语言校验**：语言只靠提示词"始终用中文回复"，无运行时检测/重问。
9. **配置根 `~/.blood-code`**：settings/sessions/logs 都在这，不共用 ~/.fx。settings 沿用 fx schema，首次从 ~/.fx/settings.json 拷贝；夹具仍从 ~/.fx 取样本。
10. **不兼容 fx 的 session 历史**（2026-12-26 确认）：resume 只读 blood-code 自家会话；不做 ~/.fx 存量导入/只读兼容。封帧格式沿用 fx v2 设计（已实现、够用），但字段可随 blood-code 需要演进，不受 fx 格式牵制。~/.fx 仍只作行为夹具来源。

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

| 里程碑 | 交付 | 收官测试数 |
|---|---|---|
| M0 摸底 | 三 spike：Lua FFI / http.tls+SSE / tui 真 pty | 3 |
| M1 能对话 | 一句话→流式→落盘（v2 封帧） | 20 |
| M2 能干活 | codemode 全链路：SSE tool_call fold→Lua 沙箱→role:tool；7 工具桥 | 51 |
| M3 能续命 | resume/--list、compaction、checkpoint 尾部回放 | 78 |
| M4 能看 | T-11 引擎抽取 + T-13 接线（inline 单线程泵） | 110 |
| M5 wave-1 | T-14 covers 收紧+硬路径 / T-15 busy 键盘泵 | 118 |
| T-16..T-30 | VT 纯终端（弃全屏）、中文退格、状态行真窗口、轮数上限、防失控、T-22..T-26 中断（头/工具期/全程/ESC/退出语义）、T-27 slash、T-28 补全、T-29/T-30 skill | 195 |

T-31..T-40（全绿，当前 242）：
- T-31/32 `/skills` 参数 Tab 补全 + `<name>` 启用（注入 `<skill_content>` user 消息）
- T-33 codemode PI 风格显示：脚本预览、嵌套调用 ✓/✗+耗时、输出预览、Took
- T-34 codemode 左侧竖线卡片（40 列 `╭─`/`╰─`、绿✓红✗、粗体名、dim 耗时/输出）
- T-35 流式 Markdown：`vt/markdown.blood` `MarkdownStream`（行缓冲、围栏、标题/粗斜/code/链接）
- T-36 `/skills` 注入消息落盘（修 `covered_seq=0`：先 `append_user` 再 push messages）
- T-37 压缩预算读 settings（`auto_compact_tokens/percent`、`compact_at_tokens`、`budget_for_settings`）
- T-38 SSE usage 实测：`usage.prompt_tokens`→`ChunkAcc/Reply/TurnOutcome`→状态行+/status 优先实测，回退估算（不改压缩阈值）
- T-39 `/copy`：复制本进程最近一条 assistant 回复原文（`spawn_stdin` 管道喂 pbcopy/xclip；`/reset` `/new` 清空），fx 三句提示
- T-40 退出打印 resume 提示：`exit_notice(id)` = `Continue session with: blood-code --resume <id>`，raw（leave_seq 后）与 cooked 退出都打；242 测试绿

收官门（未过）：双版本跑同一任务集，行为一致后 Blood 版转正。
wave-2 候选（自用撞到再做）：blobs 外置、二进制回放缓存、JSONL 治理、
fx 31% 比例压缩策略对齐、网关 /models 能力查询。
bug（open）：ISSUE-2 resume 回放历史时 Markdown 渲染丢失（prefill_lines 原文透传，未走 MarkdownStream）。

功能 plan（待排期）：
- T-41 输入历史 Up/Down：输入栏按 Up/Down 翻查本会话 user 输入（含 slash 原文）。
  - 落点：`vt/main.blood` `Edit` 加 `.HistPrev/.HistNext`（或 LineState.feed 出 `.Up/.Down`），`cli/vt.blood` raw 循环与 cooked 循环共用一份 ring（按提交顺序存，去重相邻重复；翻到最旧后 Up 不动，翻回最新后 Down 回到空行/草稿；切到 history 时保存当前草稿）。
  - 只存本进程本次会话的 user 输入（不读磁盘历史，resume 不预载）；`/quit` 等不进入。Tab 补全与 history 互斥（编辑键入后退出 history 模式）。
  - 键位确认：keys.blood 已有 `Key.Up/Down`；先确认 TextInputState 默认是否吃掉了 Up/Down（若已处理成移动光标需在 feed 前拦截）。
  - 测试：vt 层 feed 喂 `\x1b[A`/`\x1b[B`；raw 循环 pty 实测 Up 回填、Down 还原草稿；cooked 同样有效。
- T-43 输入栏 Cmd+V 粘贴图片（对齐 fx `/paste` + 粘贴图片附件）：
  - fx 参照：macOS 用 `osascript` 取剪贴板 PNG（`the clipboard as «class PNGf»`）写临时 png → 生成 image attachment；只 macos 支持，其它平台报不支持。
  - blood-code 形态：`VtContext` 或输入层加 `pending_images: Vec<str>`（临时 png 路径，放 `~/.blood-code/tmp/images/<id>.png` 或系统 temp）；
    raw 循环检测 Cmd+V（CSI u 的 `61;9u`/mac 常见 `v`? 实际终端编码需实测：kitty keyboard protocol 下 Cmd+V = `[118;9u`，非 kitty 下是普通 `v`）→ 调 `paste_image` → 输入栏显示 `[image #N]` 占位；提交时把 image attachment 放进 user 消息（OpenAI 兼容 `content: [{type:"text"},{type:"image_url",...}]`，gateway 需支持）。
  - 最小版：先只做「存图 + 占位 + 提交带 image_url」；不做缩略图渲染、不做 `/paste` 命令补齐、不做多图裁剪缩放。
  - 依赖：gateway `ChatMessage.content` 目前是 str，需要扩成可带 image parts（改动面：gateway/main、session 帧、compactor 估算、resume 回放显示）。
  - 测试：`paste_image` 命令构造纯函数；gateway 请求体带 image_url 的 golden；pty 实测 Cmd+V 后提交请求体含图片。
- T-44 UI 区分用户输入与模型输出（视觉）：
  - 现状：both 都是纯文本一行 `you: <text>` / `blood-code: <text>`（`cli/vt.blood:833` 与 `vt/main.blood:276`），无颜色/样式区分。
  - 方案（对齐 T-34 卡片语言，最小）：
    - user 行：一行 `❯ <text>`（或 `you` 前缀 dim + 正文默认色），整行 cyan/bold 前缀；多行输入缩进沿用。
    - assistant 输出保留 MarkdownStream 渲染（T-35 已做），不加前缀，段落之间加空行与 user 块视觉分开。
    - 可选：user 行上下留白一行；`╭─ you` 卡片不做（卡片留给 codemode）。
    - prefill（resume 回放）同样应用 user/assistant 样式，避免两套显示（与 ISSUE-2 一起改）。
  - 测试：vt 层行样式纯函数断言（ANSI 前缀）；pty 实测 user 输入与回复有明显颜色/符号差异。
  - 不做：主题配置、用户自定义配色。

提示词骨架（已实现于 cli/prompt.blood，五段：身份/唯一工具 codemode/沙箱规则/行为纪律/回复格式）。

## 8. 速查与活页

技术要点（踩坑沉淀，写代码前先看）：
- Lua FFI：lua_pcall 是宏→绑 lua_pcallk(L,n,r,f,0,NULL)；分配器用 luaL_newstate
- http：http.tls 独立 add；SSE 走 HttpStream.open + next_sse；本地明文网关要 StreamConfig{allow_http,allow_private_ips}；SSE 尾块 choices 可能为空（usage）
- tui：包要 ffi: Ffi {}；main 提供 Host/Libc/ExitCleanup/terminal.HostSys/TermWakeCtlSys 五件套；测试用 tui.TestApp
- Blood 语法：Option<T>；无 as 用 .to_u64()；! 非 not；try { expr? } catch { _ => ... }；${...} 内不转义引号；str 切片 s[a..b]（view 要 .clone()）
- 测试：内存盘 provide { std.sim.SimDisk(), std.sys.SimFs, ... }；写文件走 std.sys.Fs.write_all（Libc 直通在 SimFs 里 ENOENT）；TempDir 的 path() 无 ?；assert 不支持消息参数
- ISSUE-1：磁盘格式测试覆盖每种帧形态（平铺+嵌套 JSON）；seal 入参=不含顶层闭括号的前缀；worker 自报校验不可信，conductor 独立复核
- **Channel/Sink 线性契约（T-24）**：Sink 进 fork 必须在 job 内 `ch.sink()`；泵收尾用 `sink.release()` 非 `close()`（close 后 `into_vec` 掉尾字节）；`try_send` 的 Result 必须 match；join 泵之后再 `into_vec` 排干（live_view 拒先排干后 join）
- **CRC 复核口径**：`payload_crc` = std.hash.crc32c（session/main.blood:4），`seal` 补唯一 `}`（:13）。整行 = `<payload>,"crc":"<8位小写hex>"}`
  - 复核：`i = line.rfind(b',"crc"')` → `crc32c(line[:i])`（不加 `}`）与 `int(j['crc'], 16)` 比；禁止 json.dumps 重序列化
  - 帧类型字段是顶层 `type` 非 `item_type`
- 测量教训：汉字/宽字符行比对以 raw 字节为权威；termios 恢复以子进程内 stty 为权威；流式判定用内容 hash 采样 + 长任务 ≥1.5s 窗
- codemode 预算头是 Lua `-- @options:`（`//` 语法错）；macOS 无 timeout 命令（python subprocess 包超时）
- **假网关 cancel 坑（T-21）**：`Net.accept_nonblocking` 不查 cancel token，引擎提前停时 accept 永挂；cancel 后主任务 `Net.connect` poke 一下 listener 再 join；测试 replies 末尾加 done 哨兵
- **Blood 闭包传参坑（T-22）**：多行块闭包 `{ x => { ... } }` 后不能再跟实参；捕获闭包不能 let 绑定（只能内联进形参）；cancel 参数一律放闭包形参之前；`Option<CancelToken>` 是 Copy
- `rex window ls --json` 名字字段是 `label` 非 `title`
- skill 发现只认 4 根（.claude/.agents skills），系统提示词追加 `<available_skills>`

活页：
- [ ] 双版本同任务集对照 → 转正（M5 收官门，10 任务集 conductor 拟）
- [ ] 超长 JSONL 治理（SSD 紧缺，撞到体积痛点再启动）：闲置 N 天 zstd 归档（resume 透明解压）优先；红线=log.jsonl 权威只追加、派生物可重建
- [ ] minor 挂账：raw type-ahead 二次消费只一层；raw_loop/vt_run_raw 双循环体需同步；硬路径 Warning 归因保守超集；safe_cover_before 冗余防线可留可删
