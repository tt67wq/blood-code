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
| M2 能干活 | codemode 全链路：SSE tool_call fold→Lua 沙箱→role:tool→≤16 轮；7 工具桥 | 51 |
| M3 能续命 | resume/--list、compaction、checkpoint 尾部回放；16 轮 exit 1 | 78 |
| M4 能看 | T-11 引擎抽取+T-13 接线（inline 单线程泵，LuaC 不可跨 worker）；全屏壳后被 VT 取代 | 110 |
| M5 wave-1 | T-14 covers 收紧+硬路径 / T-15 busy 键盘泵 | 118 |
| T-16 VT | 弃全屏改 VT 纯终端（用户指示）：scrollback、无 1049、状态行对齐 fx、9 退出路径 termios 恢复 | 137 |
| T-17 中文退格 | 空闲输入 raw 自绘（grapheme 一下一簇），busy 路径零改动 | 152 |
| T-19 状态行真窗口 | 分母=settings context_window（1M），compact at 恒显真实触发 budget；window 0 回退 | 157 |

**M6 wave-1 完成 ✅**（T-18 thinking 展示 + T-19 真实窗口，评审双 pass 合并；合流 173 测试绿）。
T-18：reasoning/reasoning_content 双字段折叠、--effort 旗标（settings 映射校验）、TurnEvent.Thinking
只展示不落盘不喂回（评审 adversarial：8400 字思考流+工具轮+压缩+resume 全零落盘零喂回、
effort "" 请求体与 OLD 逐字节一致、只思考无正文仍空回复 Warning）。
T-20 轮数上限对齐 fx ✅（红→绿 @23a8c82，147 测试绿）：原 16 轮硬帽是自设的，Zig fx 默认不限轮
（agent_steps.zig default=0，防失控靠"重复相同失败"检测非轮数）。现默认不限轮，
BLOOD_CODE_MAX_ROUNDS 可设有限帽（0/junk=不限），Warning 显示真实帽值。
随后全屏后路物理删除（ui/ 包、cli/tui.blood、--full-tui、make full-tui/demo；144 测试绿，VT/汉字退格实测无回归）。

收官门（未过）：双版本跑同一任务集，行为一致后 Blood 版转正。
T-21 防失控检测 ✅（红→绿 @b5fa971，150 测试绿，真网关实测同参失败 3 次即停）：
同参失败计数（blake3 key，Vec 线性扫——每轮 n 极小无 HashDoS 面），第 2 次失败 tool result
追加升级指引，第 3 次干净收尾（done=true/hit_limit=false/exit 0）+ Warning；畸形参数不计入
同参失败，连续 3 轮全畸形单独停。对齐 fx tool_admission.zig。
T-22 优雅中断 ✅（153 测试绿，真网关 pty 实测 Ctrl-C/Ctrl-D 流中即停、exit 0、部分帧落盘 CRC 全过）：
optional CancelToken 贯穿 gateway→engine→VT；vt_turn 每回合一个 CancelSource，busy 泵读到
Ctrl-C/Ctrl-D 即 cancel()，平台 next_sse_with_cancel 把沉默流的 poll 切成 50ms 片每片查 cancel，
故流沉默期也能醒。中断=干净收尾（done=true/exit 0 + 专属 Warning），区别于网关失败；部分帧照落盘。
对齐 fx requestTurnCancel。

T-23 工具执行期中断 ✅（158 测试绿，真网关 pty 实测死循环脚本中 Ctrl-C/Ctrl-D 即停、exit 0、
tool_result 帧记 "script interrupted"、CRC 全过）：lua/c/fx_hook.c 一个 C count hook
（lua_sethook 每 65536 条 VM 指令非阻塞 read watch fd，可读即 luaL_error 解栈；Blood 存储闭包
不能捕获故 hook 落 C）；engine run_turn 开 pipe + fork token_pipe_bridge 任务（20ms 轮询
cancel token，取消即写一字节——脚本执行期没有事件回调，桥任务是唯一醒着的泵）；
lua.run_with_watch(script, watch_fd, call) 为沙箱中断面，fd<0 = 旧路径逐字节不变。
RunResult.interrupted 区分用户中断与脚本 bug；中断帧照落盘后干净收尾。

T-24 全程可中断 ✅（162 测试绿，真网关 pty 实测桥内 sleep 30 期间 Ctrl-C 83ms/ESC 91ms/Ctrl-D 55ms
即停、流沉默期 ~1s 内停，全部 exit 0、帧 CRC 全过）：用户实测 T-22/T-23 后仍无法中断的根因是
**键盘泵只挂在事件钩子上**——流沉默/工具执行期没有事件，按键根本没人读。修复三件：
① vt_turn 回合全程 fork keyboard_pump 任务（50ms 片 poll fd 0，退出字节即 cancel + channel 送回
quit/type-ahead，主纤维阻塞也能醒）；② bridge.dispatch_cancel 给 run_command 铺 IoChild+50ms
轮询 abort（杀+收尸），web_fetch 走 open/read_all_text_with_cancel；短工具起跑前查一次 token；
③ ESC 加入中断键（busy ESC=quit_pending 同 Ctrl+C；scan_quit 末尾孤立 ESC=中断，转义序列不误伤）。
线性契约坑（§8 已钉）：Sink 进 fork 要在 job 内 ch.sink()；收尾用 release 非 close（close 后
into_vec 拿不到尾字节）；try_send 的 Result 必须 match 消费。

T-25 ESC 真机补洞 ✅（164 测试绿）：T-24 的 ESC 只认「末尾孤立 0x1b」，但 enter_seq 开了 kitty
键盘协议（CSI >1u），Ghostty 按 ESC 实际发 `ESC[27u`——被当转义序列整段放行，永远不触发中断。
修复：vt.esc_interrupt 识别孤立 ESC、ESC+普通字节（Alt 组合）、kitty `27u`/`27;…u`/`27:…u` 三形态；
真序列（方向键/鼠标/paste）不误伤；未完成 CSI 等下一片补全；scan_quit 触发后 strip_esc 剥 ESC 键
本体保留 type-ahead。真网关 pty（TERM=xterm-ghostty）：kitty 形态 ESC 流中 0.63s 停、孤立 ESC
0.62s 停，均 exit 0。教训：**测中断键要用真终端的编码形态，pty 直写裸字节测不出协议差异**。

T-26 ESC 中断后直接退进程 ✅（165 测试绿）：T-24/T-25 的 quit_pending 被 vt_run_raw 当成
「退出程序」（沿用 T-13 busy-quit 的 deferred exit 语义）——ESC 打断一回合，进程就退出。
修复：① vt_run_raw 里 quit_pending 只表示「本回合被打断」：收尾丢 type-ahead、重绘提示符、
继续等输入（退出仍只认 q / 空闲 Ctrl+C / Ctrl+D）；cooked 路径同步去掉 return 0；
② 回合残留 type-ahead 喂回同一编辑器时曾按空闲语义解码（ESC→Clear、Ctrl+C→Quit），
Editor 加 busy 字段按 busy 语义解（出 quit_pending 不产生 Quit/Submit）；
③ 测试：vt t26（busy Editor 解码 + 空闲 Ctrl+C 仍 Quit），全量 165 绿；
真网关 pty（TERM=xterm-ghostty）：流中 kitty-ESC 中断 ~0.7-1.7s 后进程存活、提示符在、
下一回合正常提交，空闲 ESC 仍清行。
T-27 slash commands ✅（184 测试绿，T-27a+T-27b 两 worker 并行/TDD 红绿/合流 0f4f25c+b2469de）：
纯行式子集（无 fx picker/menu）：/help /status /effort [level] /compact /clear /reset /new /resume /quit(/exit)；
未知 /xxx 打印 unknown 回提示符、绝不送引擎。cli/slash.blood 纯函数（parse_slash/classify_action/help_lines/
resolve_effort/effort_levels），cli/vt.blood dispatch_slash 提交点拦截（raw+cooked）；/compact 走 engine.compact_now
（maybe_compact 加 force 参数，唯一 engine 授权改动）；/effort 改 t.settings.effort 仅会话内；/reset 只留 system；
/new 新 id 新日志。pty 实测 /help /status /effort /effort bogus /nope /quit 全过 exit 0。
教训：conductor 写 manifest ownership 必须纯路径，带括号注释会让 jev precheck 前缀匹配失败（T-27b 卡过一轮）。
T-28 slash 自动补全 ✅（188 测试绿）：提示符里 Tab 补全命令名——前缀匹配（大小写不敏感）、
唯一匹配直填、多匹配连续 Tab 在原前缀上轮换、带参命令（/effort）尾加空格；命令后已有参数
（"/effort "）不再补。cli/slash.blood 新增 complete_prefix/complete_count/complete_command/
completable_commands；vt Edit 加 Complete（空闲 Tab → Complete，busy 吞掉）；vt_run_raw 用
complete_origin 记住首按前的前缀实现轮换，新键入/提交/清行重置。pty 实测 /he→/help、/ef→
"/effort "、/q→/quit exit 0、/c 两按轮换 clear/compact。
T-29 skill 支持 ✅（191 测试绿）：只认 4 个根——工作区 .claude/skills、.agents/skills，
全局 ~/.claude/skills、~/.agents/skills（其余 fx 兼容根不扫）。每个 skill 是子目录 + SKILL.md，
frontmatter 取 name（缺省用目录名）/description（单行、引号、>/| 折叠块）；同名工作区优先。
cli/skills.blood 新增 discover_skills / parse_skill_frontmatter / skills_prompt_section；
system_prompt() 追加 fx 风格 <available_skills> 目录（只 name+description，正文不预加载，
模型想读用 read_file 桥），无 skill 时为空串，任何 IoError 兜底为空段。
T-30 /skills slash 命令 ✅（195 测试绿）：/skills 列出 4 个根发现的 skill（name: description），
无则一行提示；不进引擎、不动 messages。slash 表/help/Tab 补全都加上 skills。
pty 实测 /ski→Tab→/skills 列出 ~/.claude/skills 16 个。
wave-2 候选（自用撞到再做）：blobs 外置、二进制回放缓存、JSONL 治理（见活页）、
fx 31% 比例压缩策略对齐（现固定预算 128k，compact at 显示差异是策略不同非 bug）、网关 /models 能力查询（现读 settings metadata）。

### 提示词骨架（已实现于 cli/prompt.blood，对照参考）

模型只见一个工具，提示词就是全部的"工具说明书"。骨架五段，按需填肉：

```
你是 blood-code，一个跑在用户终端里的本地 coding agent，用 Blood 语言写成。

[1. 身份与环境]
- 工作目录、OS、日期、git 分支由运行时注入（<blood-code-turn-context> 块）。
- 始终用中文回复，结论先行，白话，不堆术语。

[2. 唯一工具 codemode]
你只有一个工具 codemode(script)。script 是 Lua 5.4 脚本，在沙箱里执行。
所有对文件、shell、网络的访问都必须写进脚本，经 tools.* 桥完成：
  tools.call("read_file",  {path = "..."})            -- 读文件
  tools.call("write_file", {path = "...", content = "..."})
  tools.call("edit_file",  {path = "...", old = "...", new = "..."})
  tools.call("glob_files", {pattern = "..."})
  tools.call("grep_files", {pattern = "...", path = "..."})
  tools.call("run_command",{command = "..."})          -- 返回 {output, exit_code}
  tools.call("web_fetch",  {url = "..."})
工具结果是 JSON 字符串，用 json 库解析后再用。

[3. 沙箱规则]
- 没有 io/os 库；文件与进程只能走 tools.*。
- 多步操作合进一个脚本，别拆成多轮调用。
- 脚本最后一行用 text(summary) 输出给用户看的结论；top-level return 无效。
- store(key, value)/load(key) 跨调用保存 JSON 值；脚本失败时该次写入全部丢弃。
- 首行 `-- @options: {"timeout_ms": N}` 可提预算（默认 30s）。

[4. 行为纪律]
- 动手前先读：改代码前先看目标文件与相邻约定。
- 互不依赖的调用合进同一脚本并行。
- 改完必须验证：跑相关测试/命令，保留真实 exit code 和输出。
- 失败先诊断再重试，不重复同一动作。
- 不 commit/push 除非用户要求；破坏性操作先问。

[5. 回复格式]
- 简短、Markdown；表格用于对比；代码块只放代码/命令/原样输出。
- 结尾一两句：没做什么、什么没验证、有什么风险。
```

对照来源：Zig 版 codemode 工具描述 + 本对话的 system prompt（行为已实证好用）。
M2 实现时按桥面实际能力裁剪，不引入未实现的工具名。

## 8. 速查与活页

技术要点（踩坑沉淀，写代码前先看）：
- Lua FFI：lua_pcall 是宏→绑 lua_pcallk(L,n,r,f,0,NULL)；分配器用 luaL_newstate（lua_newstate(NULL) 段错误）
- http：http.tls 独立包单独 add；SSE 走 HttpStream.open + next_sse；本地明文网关要 StreamConfig{allow_http,allow_private_ips}；SSE 尾块 choices 可能为空（usage），解析防空
- tui：包要 ffi: Ffi {}；main 提供 Host/Libc/ExitCleanup/terminal.HostSys/TermWakeCtlSys 五件套；测试用 tui.TestApp 不占终端
- Blood 语法：Option<T>；无 as 用 .to_u64()；! 非 not；try { expr? } catch { _ => ... }；${...} 内不转义引号；str 切片 s[a..b]（view 要 .clone()）
- 测试：内存盘 provide { std.sim.SimDisk(), std.sys.SimFs, ... }；文件写走 std.sys.Fs.write_all（Libc 直通在 SimFs 里 ENOENT）
- 教训（ISSUE-1）：磁盘格式测试必须覆盖每种帧形态（平铺+嵌套 JSON）；seal 入参=不含顶层闭括号的前缀，别用 ends_with 猜；worker 自报校验不可信，conductor 用标准解析器独立复核
- **Channel/Sink 线性契约（T-24 钉死）**：Sink 进 fork 必须在 job 内 `ch.sink()`（外面 let 绑定再 move 进 fork 被 worker_violation 拒）；泵收尾用 `sink.release()` 非 `close()`（close 后 `Channel.into_vec` 排干掉尾字节）；`try_send` 的 Result 必须 match 消费，`let _ =` 不算消费；接收端 join 泵之后再 `into_vec` 排干（live_view 拒先排干后 join）。
- **CRC 复核口径（conductor 三次踩坑，钉死）**：源码 session/main.blood:4 `payload_crc`（std.hash.crc32c Castagnoli）、:13 `seal`。整行 = `<payload>,"crc":"<8位小写hex>"}\n`，其中 **payload 是不含顶层闭括号的 JSON 前缀**（seal 负责补唯一的 `}`，嵌套括号不动）。独立复核正确做法：`i = line.rfind(b',"crc"')` → `crc32c(line[:i])`（**不加 b'}'**）与 `int(j['crc'], 16)` 比较（**hex 字符串非整数**）。禁止 json.dumps 重序列化后算 CRC（键序/空白会变）；帧类型字段是顶层 `type` 非 `item_type`。三次踩坑形态：①重序列化 ②误加闭括号 ③按 int 比 hex 字符串

测量教训（conductor/评审反复踩，钉死）：
- 汉字/宽字符行比对以 **raw 字节**为权威（pyte 续格渲染空格、屏宽截断都会假报）
- termios 恢复以**子进程内 stty** 为权威（pty master 端 tcgetattr 假阴性）
- 流式判定用内容 hash 采样 + 长任务 ≥1.5s 窗（固定屏长恒定、短任务采不到增长）
- codemode 预算头注释是 Lua `-- @options:`（`//` 语法错）；macOS 无 timeout 命令（python subprocess 包超时）
- **假网关 cancel 坑（T-21 钉死）**：`Net.accept_nonblocking` 内部 `net_wait_then_accept` 会 poll 等可读且**不查 cancel token**——引擎提前停（guard/cap break）而 replies 有剩余时，网关永阻塞 accept，`Task.join` 永挂（sample 栈：join→pool_wait→ulock_wait；网关线程：accept→poll）。修法：cancel 后主任务 `Net.connect` poke 一下 listener 再 join，网关 accept 返回后查 cancel 退出。测试 replies 末尾加 done 哨兵，guard 失效时变成 served 数断言失败而非永挂。`Net.connect(addr, timeout: Option<Timespec>)` 两参
- **Blood 闭包传参坑（T-22 钉死）**：多行块闭包 `{ x => { ... } }` 之后**不能再跟实参**（parser 报 "expected a newline or ';'"），且捕获闭包**不能 let 绑定**（只能内联进 `f: T -> R` 形参的调用）。故新增 cancel 参数一律放在闭包形参**之前**（run_turn/chat_tools_effort 的 cancel 在 on_event/on_stream 前），调用以闭包收尾。default 参数 `x: T = .None` 支持；`Option<CancelToken>` 是 Copy 可自由传。`.Scheduler` cap 覆盖 `std.tasks.Tasks` needs（PoolTasks 在 main/gateway.main provide）。
- `rex window ls --json` 名字字段是 `label` 非 `title`

活页：
- [ ] 双版本同任务集对照 → 转正（M5 收官门，10 任务集 conductor 拟）
- [ ] 超长 JSONL 治理（SSD 紧缺，撞到体积痛点再启动）：首选闲置 N 天 zstd 归档（resume 透明解压）；次选换代截断（风险高需回放护住）；红线=log.jsonl 权威只追加、派生物可重建；动手前先 du 找大头
- [ ] minor 挂账汇总：raw type-ahead 二次消费只一层（连续两 busy 回合打字丢第二层）；raw_loop/vt_run_raw 双循环体需同步；硬路径 Warning 归因保守超集；safe_cover_before 冗余防线可留可删
