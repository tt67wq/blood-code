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
| T-16 VT | 弃全屏改 VT 纯终端：scrollback、状态行对齐 fx、9 退出路径 termios 恢复 | 137 |
| T-17 中文退格 | 空闲输入 raw 自绘（grapheme 一下一簇） | 152 |
| T-19 状态行真窗口 | 分母=settings context_window，compact at 显真实 budget | 157 |
| T-20 轮数上限 | 默认不限轮，BLOOD_CODE_MAX_ROUNDS 可设帽（对齐 fx） | 147 |
| T-21 防失控检测 | 同参失败第 2 次指引、第 3 次干净收尾；畸形参数单独停 | 150 |
| T-22 优雅中断 | CancelToken 贯穿 gateway→engine→VT，流沉默期可醒 | 153 |
| T-23 工具期中断 | lua_sethook 每 65536 指令查 cancel（C hook） | 158 |
| T-24 全程可中断 | 回合全程 keyboard_pump 任务；bridge.dispatch_cancel；ESC 加入中断键 | 162 |
| T-25 ESC 真机补洞 | kitty 键盘协议 `ESC[27u` 也认（真终端编码差异） | 164 |
| T-26 中断后不退进程 | quit_pending 只表示「本回合被打断」；Editor.busy | 165 |
| T-27 slash commands | 行式子集 /help /status /effort /compact /clear /reset /new /resume /quit | 184 |
| T-28 slash 自动补全 | Tab 前缀匹配、多匹配轮换、带参命令尾加空格 | 188 |
| T-29 skill 支持 | 4 根扫描（.claude/.agents skills），<available_skills> 注入提示词 | 191 |
| T-30 /skills slash | 列出发现的 skill（name: description） | 195 |

收官门（未过）：双版本跑同一任务集，行为一致后 Blood 版转正。
T-31 /skills 参数补全 ✅（197 测试绿）：/skills 标记 has_args（补全后带空格），/skills <prefix> + Tab
按发现的 skill 名补全 /skills <name>（大小写不敏感，多匹配连续 Tab 轮换）；payload 已有空格（第二词）不补。
cli/slash.blood 新增 skill_arg_prefix / complete_skill_arg；vt_run_raw Complete 先试 skill 名再回退命令名。
pty 实测 /skills con<Tab> → /skills conductor。
T-32 /skills <name> 启用 skill ✅（199 测试绿）：payload 非空按名精确查 skill → 读 SKILL.md →
以 fx 风格 <skill_content name=... location=... complete="true"> 包裹成一条 user 消息注入 messages
（跨回合常驻，等同 fx $skill 提及）；未知名一行 "skill not found: X" 不注入；空 payload 仍列全表。
T-33 codemode 显示 UI 参考 PI ✅（201 测试绿）：ToolStart 出头部（codemode）+ 脚本源码预览（10 行），
ToolDone 出嵌套调用行（✓/✗ 名称 参数 耗时）+ 输出预览（5 行）+ Took 耗时；engine 的 ToolRun 记录
NestedCall{name,args,ok,ms} 与 ms（std.perf.now_ns），vt.Ev 镜像同步扩展。
T-34 codemode 左侧竖线卡片（方案 A，201 测试绿）：ToolStart 出 ╭─ 头部 + │ 脚本预览（10 行），
ToolDone 出 │ 嵌套调用行（绿✓/红✗、粗体名、暗色耗时）+ │ 输出预览（5 行）+ ╰─ Took 尾部；
头尾 visible 宽 40 列、加 dim 色；同名 ANSI 常量 DIM/RESET/BOLD/GREEN/RED 在 vt/main.blood。
T-35 流式 Markdown 渲染（方案 A 最小版，213 测试绿）：vt/markdown.blood 新 MarkdownStream
（按行缓冲、跨 chunk 保持 ``` 围栏）；标题加粗、**粗**/*斜*、`code` cyan、[text](url)→text (url)；
围栏内原样 dim；cli/vt.blood 的 vt_turn 事件回调接 md.feed，非 Delta 事件前与回合收尾 flush。
T-36 /skills <name> 注入消息落盘（217 测试绿）：dispatch_slash 成功启用时先
t.log.append_user(t.turn, msg)? 再 push 进 messages（写帧失败走 ? 上报、不注入不打印），
修掉 T-32 未落盘 skill user 消息导致 covered_seq 首条失配返回 0 → 压缩失效；
回归测试 4 条（落盘帧、checkpoint covers>0、resume 只出现一次、失败不注入）。
T-37 压缩预算读 settings（226 测试绿）：config.Settings 增 auto_compact_tokens/percent（fx 口径：
percent 10..80、tokens≥50k、非法回退 0）；compactor.compact_at_tokens(usable,percent,tokens) 纯函数
（窗口未知回退 128_000）；budget_for_settings 接线 cli/main + cli/vt（env 覆盖仍优先）。
wave-2 候选（自用撞到再做）：blobs 外置、二进制回放缓存、JSONL 治理、
fx 31% 比例压缩策略对齐、网关 /models 能力查询。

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
