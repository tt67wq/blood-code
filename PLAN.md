# fx → Blood 功能迁移：规划与施工文档

一份文档两用：前半是规划和已定决策，后半是照着开工的施工步骤。
源规格：/Users/admin/Project/Zig/fx（Zig 版，commit 9c8d489bab，版本 0.0.17）。
目标仓库：本仓库 blood-code。工具链：blood 0.0.22。

## 1. 定性：功能迁移，不是源码翻译

Zig 版 fx 只当**行为规格**用：跑它、抓输入输出、录会话样本，做成回放夹具。
Blood 版按 Blood 的习惯重新设计，模块划分、类型、行数都不与 Zig 版对应。

保真契约（只有这四样）：

| 契约 | 原因 | 依据 |
|---|---|---|
| session.json 磁盘格式 | 用户数据，旧会话必须可读 | src/core/session/session_store_paths.zig:27 |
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
6. **不做 fx ask**（2026-12-26 确认）：ask_user_question 工具及整套问答 UI 不迁（Zig 侧核心 6 文件 4651 行，另 46 个文件有引用）。agent 需要澄清时直接在回复文本里问，不走结构化提问工具。
7. **codemode 是一等公民**（2026-12-26 确认）：模型工具面只有一个 `codemode`（Lua 脚本），没有可选开关。read_file/write_file/edit_file/glob_files/grep_files/run_command/web_fetch 全部作为沙箱内 tools.* 桥存在，不注册为独立模型工具。协议层只解析一种 tool_call；工具执行入口在桥的宿主侧。原 M2（工具）与 M4（codemode）合并。
8. **不做回复语言校验**（2026-12-26 确认）：response_language 守护（Zig 侧 2 文件 561 行 + 13 个文件引用）不迁。回复语言只靠提示词一句"始终用中文回复"，不做运行时检测/重问。
9. **配置根 `~/.blood-code`**（2026-12-26 确认）：settings.json、sessions/、logs 都在这个目录下，不共用 ~/.fx。settings.json 的字段格式沿用 fx 的 schema（provider/base_url/models），首次运行可从 ~/.fx/settings.json 拷一份当起点；录夹具仍从 ~/.fx 取真实样本。

裁剪在 Zig 版里对应的规模（仅说明砍掉的复杂度，不是工作量预算）：
permissions 13,436 行 + 审批 UI 5,585 行 + MCP 三块 41,783 行 + QuickJS 路径约 4,500 行。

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

- **Blood pre-alpha**：1.0 前不保兼容。每个里程碑锁定 BLOOD_TOOLCHAIN=0.0.22，升级单独排期。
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

## 6. 仓库结构（M1 建立，随里程碑生长）

```
blood-code/
  workspace.blood        # 成员清单
  PLAN.md                # 本文档
  fx/                    # 主程序包
    package.blood
    src/main.blood       # CLI 入口
    src/agent/           # agent 循环、compaction
    src/gateway/         # http+sse 客户端、协议编解码
    src/tools/           # 内置工具 + codemode Lua 宿主
    src/session/         # session.json 读写、resume
    src/ui/              # pkg/tui 之上的界面
    src/config/          # settings.json
  lua/                   # vendor/lua C 包（FFI）
    package.blood        # Ffi.c_sources
    c/                   # 从 Zig 版 vendor/lua 照搬的 C 源码
  fixtures/              # 行为夹具（网关报文、session 样本、任务输出）
```

## 7. 里程碑施工步骤

### M0 摸底（三个 spike + 录夹具）

任一 spike 失败都改变后续路线，所以先做。

```bash
cd /Users/admin/Project/blood-code
blood new fx --workspace
```

- spike 1：建 lua 包，拷 Zig 版 vendor/lua 的 C 源码进 c/，
  `Ffi { common: Link { c_sources: [...] } }` + `extern service` 声明
  lua_newstate / luaL_loadstring / lua_pcall 三个符号起步，
  测试跑通 `return 40 + 2` 得 42。参考 `blood guide ffi`。
- spike 2：`blood pkg add http`（按提示加 caps/grants，含 http.tls），
  用真实网关凭证发一条 chat completions 请求，收 SSE 到 [DONE]。
  凭证从 ~/.fx 现有配置读，不写进仓库。
- spike 3：`blood pkg add tui`，画一屏静态 transcript（标题+消息+输入框）。
- 夹具：跑 Zig 版录三类样本进 fixtures/——
  完整网关请求/响应报文（含工具调用轮）、若干真实 session.json、
  三个典型任务的终端输出。

验收：三个 spike 各自 `blood test` 通过；fixtures/ 有三类样本。

### M1 能对话（最小 agent 循环）

- 建第 6 节目录骨架；config 读 ~/.blood-code/settings.json（provider、base_url、model；schema 沿用 fx）。目录或文件不存在时报清晰错误并提示从 ~/.fx/settings.json 拷贝。
- gateway：请求编码 → http.tls 发送 → SSE 逐事件解码 → 文本增量回调。
  报文以 fixtures 为准，先只支持文本，无工具。
- session：新会话写 ~/.blood-code/sessions/<id>/session.json（格式对照夹具），追加消息。
- CLI：`blood-code "一句话"` 流式打印回复后退出；会话写 ~/.blood-code/sessions/。（新 agent 名暂定 blood-code，与仓库/配置根一致；要改名说一声）

验收：真实对话一轮成功；session.json 与 Zig 版同构（字段级对照夹具）。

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

### M3 能续命（会话完整语义）

- resume：读 Zig 版留下的旧 session.json 继续对话（只读兼容优先）。
- compaction：超长历史压缩，语义对照 Zig 版 compactor 行为。
- 写路径回放测试先行：旧样本读→写→再读，字节级或语义级一致。

验收：拿 Zig 版真实旧会话 resume 成功；compaction 夹具通过。

### M4 能看（TUI 完整体验，原 M5）

- pkg/tui 重搭：transcript 滚动区、输入框、footer 菜单、流式渲染。
- 不做审批屏。主题/快捷键对齐使用习惯即可，不追像素级复刻。
- 典型任务逐屏对照 Zig 版输出（fixtures 第三类）。

验收：三个典型任务全程在 TUI 里完成，无渲染错乱。

### M5 收尾（自用切换，原 M6）

- 双版本跑同一任务集，行为一致后 Blood 版转正。
- 缺啥补啥清单进本文档第 8 节。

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

## 8. 待办与缺口的活页（自用中随手记）

- [x] spike 1 完成（2026-12-26）：fx/lua 包，32 个 C 文件 + 7 个符号绑定，2 测试通过、lint 0 findings。注意：lua_pcall 是宏，绑 lua_pcallk；分配器用 luaL_newstate 自带，lua_newstate(NULL) 会段错误
- [x] spike 2 完成（2026-12-26）：fx/spike_http 包。https://example.com TLS 1.3 握手 200/577B；本地 magpie 网关 SSE 6 事件收齐 [DONE]，模型回"spike2 ok"。要点：http.tls 是独立包需单独 pkg add；SSE 走 HttpStream.open + next_sse；本地明文网关要 StreamConfig{allow_http,allow_private_ips}；workspace 级 Grant 三条照 pkg add 提示写
- [x] spike 3 完成（2026-12-26）：fx/spike_tui 包。TestApp 无头测试 5 断言过；真实 pty 里跑 main，四块内容全上屏，q 退出 exit 0。要点：包要 ffi: Ffi {}（终端走 libc）；main 提供 std.sys.Host/Libc/ExitCleanup/terminal.HostSys/TermWakeCtlSys；测试用 tui.TestApp.new + app.draw + app.contains，不占终端
- [x] 夹具：SSE 骨架 + 真实会话 log.jsonl 样本已录（fixtures/）；完整工具调用轮报文 M2 补
- [x] M1 config/session 由 conductor 实现（TDD 红绿）；gateway(T-1)/CLI(T-2) 派 worker 并行交付，独立评审 pass 后合并，全量 15 测试绿，已推 GitHub（tt67wq/blood-code）
- [x] T-3 集成完成：`blood run cli.main -- "一句话"` → 流式回复 → ~/.blood-code/sessions/v2/ 落盘；conductor 独立 e2e：三帧 JSON+CRC 全过
- [x] ISSUE-1 修复（T-4，2 轮）：seal 双闭括号 + ends_with 误剥嵌套括号；教训：磁盘格式测试必须覆盖每种帧形态（平铺+嵌套）
- [x] **M1 完成**：能对话（config+gateway+session+CLI），全量 20 测试绿，已推 GitHub
- [x] pkg/tui 能画 fx 式界面（spike 3）；帧率压测留给 M4 上真实流式渲染时做
- [x] http.tls 真实握手已验证（example.com；生产网关本身是本地明文，HTTPS 需求只剩未来远程 provider）
- [ ] Zig 版 chat_completions.zig:11 引用 permissions/auto_classifier，裁剪后该行为是否需要替代：M2 动手时确认
