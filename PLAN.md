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
- 每处理/合并完 PLAN 里一项 → 立刻做一次 PLAN 瘦身（已完成压成一行进留档、剩余重排、更新测试数与 PR 台账）。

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

M0–M5 + T-16..T-87 全部完成（详情见 git log 与 .agents/tasks/）；当前 639 测试绿，blood 0.0.26。
**PLAN 无未完成项**（2026-12-29）。已完成项见 §8 留档。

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

### PR 台账（tt67wq/blood-code，2026-12-29）

- 已合入 main（639 测试绿）：#53 HistoryCut、#14 slim（含 #36）、#55+#56 草稿/排队（含 #39）、#43/#51/#57（`reset_through_seq`、切词、`/context --source`）。
- 建议关（已被 main 取代）：#54（重复 B/T-81）、#52（重复 theme）、#20（重复窄表格）；#54 的 hardlink 防 TOCTOU / compactor 工具 ID 校验可 cherry-pick。
- 未入 PLAN：#47 read_file 行范围、#48 run_command 诊断尾、#49 stdin 单轮、#50 compact focus。未 push、未关单。

### 已取消（不再做）
双版本同任务集对照 → 转正；超长 JSONL 治理（zstd 归档）。

### 不搬（记录）
MITM 代理与 20+ 客户端适配、SQLite/MySQL 会话仓储、四个顶层工具（破坏 codemode 唯一工具）、模型主动 nudge 压缩（先不做）、多代 LSM 全量实现（先块化后按需高层折叠）；MIT 代码若照抄需评估署名条款。

### 已完成（留档）
- D `/expand` + 块 id（T-87，merge `e6d10f1`）：`SummaryBlock.id`（旧日志补 1..n，折叠块 max+1）；块消息头 `[conversation summary] b{id} seq {from}..{to}`（`block_message`）；`/expand <bN|#N|N|关键词>` 从 log 取 covered 原始帧（6000B UTF-8 截断、关键词最近 4 帧、每会话 3 次），落 user 帧并重注入 messages；slash help/补全/classify 接线。
- C 摘要块化 + 多代折叠（T-83 `6784804` / T-85 `e2526ad`）：checkpoint 带 `blocks`（SummaryBlock id/from/to/level/summary；旧单 summary 迁移 1 块）；每次只折新增区间、旧块不重写（稳定前缀）；>4 块或 >4096B 经 gateway 折 level+1 高层块（失败 Warning 保留原块）。
- `/context --source` 原文查询 + 依赖（PR #43/#51/#57，`a2ee10b`）：`cli/context_source.blood`；`reset_through_seq`（#43）；`slash_word_end` 切词（#51）。
- session slim（PR #14，`c8cd847`）：`--slim <id>` 用 SessionCopy 复制首问+最新块+尾段成新会话。
- 回合中草稿/排队指导（PR #55 `1116b71` + #56 `710c587`，含 #39）：`cli/busy_input.blood`/`busy_view.blood`/`turn_input.blood`；Enter 排队，下一模型请求前 drain。
- B 大工具结果外置 + CAS（T-81，`e6f3610`）：`session/blob.blood` BLAKE3 CAS `~/.blood-code/blobs/<hex64>`；>16384 字节外置（2KB UTF-8 预览+字节数+路径），日志全文、缺 blob 回退原文。
- 宽表格排版（T-69/T-71，`e72b4a7`）：`Line.table` + `fit_widths` + 窄屏 key:value fallback。
- theme 对齐 fx（T-73 → T-75/77/79，`0ba507e`）：fx_dark/fx_light 色板；`~/.fx/themes/*.json`（hex/256、sibling、回退）；996n 探测 + probe 前移。
- A 摘要质量（结构化模板+首条 user 保留）；D 的 `/context`；glob_files UTF-8 崩溃；T-56..T-61 VT 外观（细节 git log）。
