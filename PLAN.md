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

## 3. Blood 版目标形态

```
CLI 入口 ──> agent 循环 ──> 网关客户端（pkg/http + SSE）
                │──────> codemode（唯一模型工具，Lua 沙箱）
                │             └─ tools.* 桥 ──> Fs / shell / web（宿主侧执行入口）
                │──────> 会话存储（session.json 兼容）
                │──────> TUI（pkg/tui）
配置（~/.blood-code/settings.json）──> agent 循环
codemode ──> vendor/lua（FFI）
```

现成包直接吃掉 fx 手写基建，不再造：

| 能力 | Blood 方案 |
|---|---|
| HTTPS + SSE + 连接池 | pkg/http + http.tls |
| 终端 UI、输入解码 | pkg/tui + terminal + ansi |
| 目录遍历（.gitignore） | pkg/walk |
| 模糊匹配 / diff / 正则 / 高亮 | pkg/fuzzy、diff、regex、syntax |
| Markdown 渲染 | pkg/md |
| 子进程、伪终端 | std.sys.Process + pkg/pty |
| Lua 引擎 | vendor/lua + Ffi.c_sources |

Zig 版的 compactor、profiles、recovery 按需并入相邻模块，不单独建包。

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

## 6. 仓库结构（实际，随里程碑生长）

```
blood-code/
  PLAN.md  fixtures/            # 本文档 + 行为夹具（网关报文含工具轮、session 样本）
  blood-code/                   # workspace（workspace.blood 锁 toolchain + grants）
    lua/        # vendor Lua 5.4 C 源码 + FFI 绑定（M2 扩宿主面）
    config/     # 读 ~/.blood-code/settings.json
    gateway/    # chat SSE 客户端（M2 加 tool_call 协议）
    session/    # log.jsonl crc32c 封帧、追加、回放
    cli/        # 入口：一句话 → 流式回复 → 落盘
    bridge/     # M2 进行中：7 工具统一 dispatch
    spike_http/ spike_tui/      # M0 探路存档
```

## 7. 里程碑施工步骤

### M0 摸底 — 完成
三 spike 全过：vendor Lua FFI 可编译调用；http.tls 真握手 + 真网关 SSE；pkg/tui 无头 + 真 pty 上屏。技术要点见第 8 节速查。

### M1 能对话 — 完成
`blood run cli.main -- "一句话"` → config → gateway 流式 → session 落盘（与 Zig 封帧逐字节同构）。20 测试绿。

### M2 能干活（codemode + 工具桥，原 M2/M4 合并）

- lua 包从 spike 1 的 7 个符号扩到宿主所需符号面（对照 Zig 版
  src/tools/codemode/lua_host.zig 按需查，不逐行译）。
- 宿主：tools.call 桥、@options 头解析、超时预算、输出截断、store/load。
- 桥面 7 个工具：read_file、write_file、edit_file、glob_files、grep_files、
  run_command、web_fetch。不含 ask_user_question（决策 6）。
  语义对照 Zig 版 src/tools/ 同名工具；全部经同一宿主侧执行入口（未来权限门插入点）。
- 协议：请求 tools 数组只有 codemode 一项；解析其 tool_call（script 参数），
  沙箱执行，结果作为 tool 消息回传，循环到最终文本。
- system prompt 说明 tools.* 用法（对照 Zig 版 codemode 的提示词，按需裁剪）。

验收：夹具工具调用轮回放通过；真实任务"读文件并改一行"由模型写 Lua 脚本完成；
本规划对话用过的 Lua 用法（tools.call、text、store/load）全部可跑。

### M3 能续命（会话完整语义）— 完成（resume/compaction/checkpoint；blobs 与二进制缓存留 M5 按需）

- resume：`--resume <id>` 读自家 ~/.blood-code 会话继续对话（决策 10：不碰 ~/.fx 存量）。CLI 加会话列表（最近 N 个）供挑选。
- compaction：超长历史压缩，语义对照 Zig 版 compactor 行为。
- 长日志三件套（Zig 版实测规格作参考，按 blood-code 需要裁剪实现）：
  - recovery.json 检查点：**事件驱动，非定时**——每次发网关请求前 + 中断/最终回复时写（orchestrator persistRecoveryCheckpoint）；恢复时日志只回放边界之后的尾部。
  - history-cache.bin 二进制回放缓存：**可写 open 时扫描全日志重建**，commit 时不追加；逐帧 CRC + 水位绑定日志字节范围，缓存坏了/对不上就弃用回退原始 JSONL（日志永远是权威）。
  - blobs/：大 payload（图片、大工具输出）按 sha256 存文件，日志只留名字（真实样本：80MB 日志旁 2.6 万个 blob）。
- 写路径回放测试先行：自家样本读→写→再读语义一致；每种帧形态（平铺+嵌套）全覆盖。

验收：自家真实会话 resume 后继续对话成功（模型记得上文）；compaction 夹具通过；检查点/缓存损坏时回退原始日志不丢数据。

### M4 能看（TUI 完整体验，原 M5）— 进行中

M4 完成 ✅：T-11 引擎抽取 + T-12 TUI 壳 + T-13 接线全部三签合并（110 测试绿）。--tui / --tui --resume 真 pty 验证（真流式 21+ 采样点、busy-quit 等落盘、winsize 同步、CLI/TUI 双路帧序逐字段一致）。make tui 可用。线程模型：inline 单线程泵（LuaC extern 不可跨 worker）。非阻塞挂账 M5：busy 回合中键盘不回显（缓存不丢）。
T-13 接线注意（T-12 评审留）：宿主 winsize 要同步进 shell State（现在固定 80 列折行，宽屏不利用新增宽度）。
wave-2：T-13 接线（真引擎喂 TUI、--tui 入口、session 落盘复用）等前两路交付。

- pkg/tui 重搭：transcript 滚动区、输入框、footer 菜单、流式渲染。
- 不做审批屏。主题/快捷键对齐使用习惯即可，不追像素级复刻。
- 典型任务逐屏对照 Zig 版输出（fixtures 第三类）。

验收：三个典型任务全程在 TUI 里完成，无渲染错乱。

### M5 收尾（自用切换，原 M6）— 进行中

wave-1 完成 ✅（T-14 covers/硬路径 + T-15 busy 键盘泵，118 测试绿）。
**方向变更（用户指示）：弃全屏 TUI，对齐 Zig fx 的 VT 纯终端方案**——正常滚屏进 scrollback、
无 alternate screen、底部状态行 `[blood-code] context … tokens (…%), compact at …`（Zig orchestrator.zig:6715 格式）。
T-16 VT 模式三签已合并 ✅（137 测试绿）：无参/make tui 进 VT（scrollback 流式、无 1049、状态行格式对齐 fx；
busy raw 键盘泵 Ctrl+C/D 延迟落盘退出、type-ahead 不丢、9 条退出路径 termios 恢复实测含 SIGTERM/ABRT 兜底）。
旧全屏 --full-tui 留后路。minor 挂账：run_turn_raw 冗余 fails、状态行 window 分母暂显预算同值（真 window 需网关能力查询）。
wave-2 候选（按需，自用撞到再做）：blobs 外置、二进制回放缓存、JSONL 治理（见活页）、优雅中断。
收官门：双版本跑同一任务集，行为一致后 Blood 版转正。

### M2 提示词骨架（codemode 一等公民的 system prompt）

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
- **CRC 复核口径（conductor 三次踩坑，钉死）**：源码 session/main.blood:4 `payload_crc`（std.hash.crc32c Castagnoli）、:13 `seal`。整行 = `<payload>,"crc":"<8位小写hex>"}\n`，其中 **payload 是不含顶层闭括号的 JSON 前缀**（seal 负责补唯一的 `}`，嵌套括号不动）。独立复核正确做法：`i = line.rfind(b',"crc"')` → `crc32c(line[:i])`（**不加 b'}'**）与 `int(j['crc'], 16)` 比较（**hex 字符串非整数**）。禁止 json.dumps 重序列化后算 CRC（键序/空白会变）；帧类型字段是顶层 `type` 非 `item_type`。三次踩坑形态：①重序列化 ②误加闭括号 ③按 int 比 hex 字符串

活页：
- [x] T-19 状态行真实窗口合并（红 d3b8284→绿 f6830e2，157 测试绿）：分母=settings context_window（1M），pct 封顶 100，compact at 恒显真实触发 budget；window 0 回退与旧公式 17 组对拍逐字一致；坏 metadata 9 形态全 0 不报错；压缩判据零改动。评审预演 T-18 合并：仅 config/main.blood 2 hunk 同插入点冲突，union 机械可解（vt/cli/vt 自动干净）
- [ ] T-18 thinking 展示最小版（fx1）仍在跑。T-18：reasoning/reasoning_content 双字段折叠+--effort 旗标+TurnEvent.Thinking 只展示不落盘不喂回（用户确认设计；ProviderReplay 不做撞到再说）；T-19：分母=settings model_metadata.context_window（1M），compact at 仍显示真实触发点 budget（不引入 fx 31% 比例压缩，策略不同非 bug），无 metadata 回退现行为。共享文件 config/main.blood、cli/vt.blood、vt/main.blood 已划分领地（T-18=Ev/Thinking 路径，T-19=status_line 路径），冲突 conductor 合并时处理
- [x] T-17 中文退格修复合并（红 e06dce2→绿 1bc7c2e，152 测试绿）：空闲输入 raw 自绘（LineState grapheme 退格+redraw_seq 宽度光标），一次 enter_raw 覆盖全程，T-16 五函数逐字节 IDENTICAL；评审 8 信号路径 termios 恢复实证、ESC 分读探针、宽字符光标插入实测。测量教训：汉字行比对以 raw 字节为权威（pyte 宽字符续格渲染空格）、termios 以子进程内 stty 为权威（master 端 tcgetattr 假阴性）
  - minor 挂账：raw 路径 type-ahead 二次消费只一层（连续两回合 busy 打字极端场景丢第二层）；raw_loop 与 vt_run_raw 双循环体需同步维护
- [x] M0/M1/M2 完成，已推 GitHub；**M2 收官：blood-code 能干活**（51 测试绿，模型写 Lua 经 tools.* 桥读写文件/跑命令）
- [x] M2 wave-1：T-5 Lua 宿主（prelude+coroutine 桥，无 C 回调过 FFI）+ T-6 工具桥（7 工具）双评审 pass 已合并
- [x] T-7 协议接线评审 pass 已合并：codemode 全链路（SSE tool_call fold→lua 沙箱→role:tool 回传→循环≤16 轮）；conductor+评审双独立真网关 e2e
- [ ] 超长 JSONL 磁盘治理（用户提出，SSD 紧缺；**先不做**，自用撞到体积痛点再启动）：
  1. 首选**归档压缩**：会话闲置 N 天后 log.jsonl → zstd 压成 log.jsonl.zst（文本压缩比通常 10x+），resume 时透明解压；blobs 已是内容寻址，跨会话去重天然可做
  2. 次选**换代截断**：把最近 checkpoint 之后的状态写成新 generation 日志，旧代归档压缩（Zig 版有 log_generation 机制可对照）；风险高于归档，需回放测试护住
  3. 红线：log.jsonl 是权威、只追加不涂改的契约不破；任何治理都是"派生物可重建"（同 history-cache 思路）；动手前先量 du 找大头（大概率是 blobs 不是日志）
- [x] fx/ workspace 目录已改名 blood-code/（51 测试绿；顺手修掉 gateway 测试写死已删 worktree 夹具路径的隐患）
- [x] T-8 工具轮帧+resume+--list 评审 pass 已合并（63 测试绿；conductor 独立 e2e：resume 正确复述上文、7 帧 JSON+CRC 全过）
- [x] T-9 compactor 评审 pass 已合并（70 测试绿；切割不劈工具轮经对抗性用例实测；view [T]→[T] 借用系 0.0.23 工具链缺陷已声明）
- [x] T-10 评审 pass 已合并；**M3 完成**：多轮 resume + compaction + checkpoint 尾部回放（78 测试绿；conductor 独立 e2e：压缩后凭摘要答对早期事实、checkpoint 后再 resume 仍记得）
- [x] **M5 wave-1 完成**：T-15 busy 键盘泵 + T-14 covers 收紧/硬路径双评审 pass 已合并（118 测试绿）。covers=被摘要前缀末帧 seq（不吞 pending user、不劈工具轮，防御层拒绝 tool_calls 帧）；摘要失败+400 硬收尾 exit 1 恰 2 次请求；busy 中实时回显/滚动/Esc（残留窗口=引擎事件间隔，流式 <100ms）。minor 挂账：硬路径 Warning 归因文案是保守超集
- [x] M3 顺手项已清（T-10）：16 轮 stderr+exit 1（真实触发验证）、string.dump nil、resume 单次 replay
- [ ] Zig 版 chat_completions.zig:11 的 auto_classifier 引用裁剪影响：M2 动协议时确认
- [ ] tui 帧率压测：M4 上真实流式渲染时做
