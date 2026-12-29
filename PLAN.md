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

M0–M5 + T-16..T-65 全部完成（详情见 git log 与 .agents/tasks/）；当前全量 609 测试绿，blood 0.0.26。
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

### 未完成（按性价比排序，2026-12-29 重排）

1. ~~B 大工具结果外置 + CAS blob~~（已落 T-81）
2. C 摘要块化 + 多代折叠（M+，D 的前置）
3. D 剩余 /expand + 块头 id/seq（M，依赖 C）
4. ~~session slim~~（已落 PR #14）
5. ~~turn 执行中输入栏可编辑/排队指令~~（已落 PR #55+#56）

#### 1. B：大工具结果外置 + CAS blob（M+，T-81 已落）

- [x] 大工具结果外置（CCR 思路）+ 会话内容寻址 blob（CAS，fx `blobs/` 思路）：
      ① 大对象按 BLAKE3 哈希存 `~/.blood-code/blobs/<hex64>`（复用 std.hash.Blake3）；临时文件 + 原子 rename；同哈希已存在直接复用、不改写；跨会话去重。
      ② `tool_result` 内容 > 16KB（T-81 定死 16384 字节；预览前 2KB 按 UTF-8 字符边界）→ 全文写 blob，发请求/重建消息只留「预览 + 总字节数 + blob 绝对路径」，模型用 read_file/run_command 读回；阈值以下不动。
      ③ 日志仍是唯一真相：`log.jsonl` 的 tool_result 帧保留全文（CRC 不变）；live 发请求与 resume `history_from` 走同一外置函数；blob 缺失回退原文；旧会话兼容。
      ④ slim 不复制 blob、不自动 GC、不自动删源。
      落点：`session/blob.blood`（新）+ `cli/engine.blood`（live 消息）+ `cli/resume.blood`（history_in）。

#### 2. C：摘要块化 + 多代折叠（M+）

- [ ] C（P0）摘要块化 + 多代折叠：session checkpoint 扩成摘要块列表（或新增块帧；保留 `covered_seq` 语义，兼容旧会话；`session/main.blood:114`、`cli/engine.blood:380-430`）；每次只折叠新增区间，旧块不重写；system+旧块构成稳定前缀（prompt cache 更友好）；块过多/过大时把最旧几块折成高层块。

#### 3. D 剩余：/expand + 块头 id/seq（M，依赖 C）

- [~] D（P1）可恢复/可观测：块头带 `id + 覆盖 seq 区间`；`/expand <块id|关键词>` 从 `~/.blood-code/sessions/v2/<id>/log.jsonl` 取原始帧、按 token 上限截断重注入（单次上限 + 块数上限）；`/context` 已落；**`/context --source` 已落（PR #57 合 `a2ee10b`：查当前 checkpoint 覆盖范围内的原文片段，`--source <字面串>` 过滤，只读）**；**`/expand` 与块头 id/seq 仍待做（依赖 C）**。

#### 4. session slim（M，已落 PR #14）

- [x] **已落（PR #14 合 `c8cd847`；596/596 测试绿）**：`session/copy.blood`（SessionCopy：校验/附件复制/临时目录复验/原子发布，来自 #36）+ `session/slim.blood`（slim 用 `history_cut` 保留首问+最新 checkpoint+未覆盖尾段，重编 seq、保留 turn）+ `cli/resume.blood` `--slim <id>`；7 个 PLAN #4 测试点全有对应用例（源<新、源不变、history 等价、续聊 turn 接续、无 checkpoint 拒绝零残留、未引用图片不复制、列表含新 id）。需求原文留档：
  session slim（参考 fx `fx session slim <id>`，ISSUE-77 plan A）：把已压缩会话瘦身成新会话（新 id；源不动仍可 resume/删除）：
  • 切点 = 最新 `context_checkpoint`（`covers_through_seq=C`、summary）；新 log = `session_created` + checkpoint（重发时 `covers=0`）+ 原 seq > C 的尾段帧重编 seq（保留原 turn）；
  • 只复制被保留帧引用的 `images/*`；坏日志/缺图/缺摘要 → 拒绝且零残留；临时目录原子改名；
  • 入口建议 `blood-code --slim <id>`（输出 copied / history_turns / size_bytes / resume）；无 checkpoint → 非零退出提示先 /compact，零残留；
  • 非目标：不自动删源、不替代压缩策略。
  测试点：源字节 < 新字节、源不变可 resume、副本 `history_from` 与源等价（含工具轮/多代 checkpoint 只取最新）、resume 续聊 turn 接续、无 checkpoint 拒绝零残留、未引用图片不复制、`--list` 含新 id。

#### 5. turn 执行中输入栏可编辑/排队指令（M+）

- [x] **已落（PR #55 合 `1116b71` + PR #56 合 `710c587`；583/583 测试绿）**：`cli/busy_input.blood` + `cli/busy_view.blood` + `cli/turn_input.blood`（回合中草稿可见可编辑 + Enter 排队，下一模型请求前注入；含 #39 忙碌键解码）。需求原文留档：
  现状：raw 回合中 `keyboard_pump`（`cli/vt.blood`）只把按键塞 `ahead`，屏幕不显示输入栏，turn 结束才 `consume_ahead` 喂回编辑器。需求：turn 进行中输入栏仍可见可编辑（输入/退格、中文、多行；busy 期可禁 Tab 补全/ghost），与流式正文/spinner/工具卡并行互不覆盖、不污染 scrollback；Enter 提交进「排队指令」：每个模型请求前 drain，按序作为新 user 消息追加进 `messages` 并落 user 帧（covered_seq/历史/resume 对齐）；turn 提前结束/取消时排队不丢（转下一 turn 或回填输入栏）；Ctrl-C/Ctrl-D/ESC 仍优先中断。避免双线程抢 Stdio/Editor（单一渲染权或事件通道）。落点：`cli/vt.blood`、`cli/engine.blood`（run_rounds 每轮 drain）、`compactor`；cooked fallback 沿用现有 type-ahead。

### 待收 PR 台账（tt67wq/blood-code，2026-12-29 新到 11 个；未合并）

**已由 main 取代 / 重复，建议关（不再收）**：

| PR | 内容 | 结论 |
| --- | --- | --- |
| [#54](https://github.com/tt67wq/blood-code/pull/54) | 大工具结果外置到 `~/.blood-code/blobs` | **重复**：B 已由 T-81 落（`e6f3610`，548 测试绿）。PR 54 额外有 hardlink 发布防 TOCTOU、compactor 工具 ID 校验，可选 cherry-pick；否则关 |
| [#52](https://github.com/tt67wq/blood-code/pull/52) | settings.theme 选终端明暗 | **已被取代**：T-73（`4843e89`）+ T-75/77/79（`0ba507e`）已做并超出（读 ~/.fx/themes JSON、996n 探测、probe 前移）；关 |
| [#20](https://github.com/tt67wq/blood-code/pull/20) | 窄屏中文表格按可用列宽排 | **已被取代**：T-69/T-71（`e72b4a7`）已做题述全部（Line.table、最小列宽、key:value fallback）；关 |

**直接命中 PLAN 剩余项（`git merge-tree` 结果：55/56 CLEAN→已合，53/54/57/14 在 `cli/resume.blood` 等冲突）**：

| PR | 内容 | PLAN 落点 | 状态/备注 |
| --- | --- | --- | --- |
| [#53](https://github.com/tt67wq/blood-code/pull/53) | `HistoryCut` 统一摘要覆盖/首问/尾段选择 | C 的前置（非 C 本身） | **已合**：`6a7a65b`，merge `a785c5c`（rebase 解 `cli/resume.blood` 冲突：保留 T-81 blob 外置 + 换用 `history_cut`；586/586）；`session/history.blood` 新 `HistoryCut`/`CheckpointScope`/`history_cut`/`in_tail`，`Log.append_checkpoint` 加可选 scope（turn/reset_through_seq），不实现块化/多代折叠 |
| [#14](https://github.com/tt67wq/blood-code/pull/14) | `--slim` 摘要+首问+尾段 → 新会话 | PLAN #4 session slim | **已合**：`git diff pr/53..pr/14` 3-way 贴上 → `350a4de`，merge `c8cd847`（rebase 解 `cli/resume.blood` `history_from` `needs` 冲突；含 #36 SessionCopy；596/596） |
| [#57](https://github.com/tt67wq/blood-code/pull/57) | `/context --source` 只读查摘要原文片段 | PLAN #3 D（部分：可观测） | **已合**：依赖链 `538468a`(#43) → `3678ed8`(#51) → `472512b`(#57)，merge `a2ee10b`（无冲突；609/609）；不做 `/expand`、不加块头 id/seq、不动磁盘格式 |
| [#55](https://github.com/tt67wq/blood-code/pull/55) | 回合中草稿可见可编辑（BusyView） | PLAN #5 前半 | **已合**：squash-rebase 到 main → `11c23f6`，merge `1116b71`（含 #39 忙碌键解码；572/572） |
| [#56](https://github.com/tt67wq/blood-code/pull/56) | Enter 排队，下一模型请求前注入 | PLAN #5 后半 | **已合**：`git diff pr/55..pr/56` 3-way 贴上 → `ce78696`，merge `710c587`（583/583） |

**其余新 PR（不在 PLAN）**：#47 read_file 行范围、#48 run_command 诊断尾、#49 stdin 单轮、#50 compact focus。**#51（命令切词边界，`3678ed8`）与 #43（重置后压缩/恢复边界，`538468a`）已作为 #57 依赖链合入**（#51 只改 `cli/slash.blood` 切词；#43 改 `cli/engine.blood`/`main`/`vt` + 新增 `cli/coverage_tests.blood` 172 行，reset_through_seq 生效链）。

**PLAN 剩余项对应结论**：
- #1 B → 已由本仓 T-81 完成；
- #2 C 摘要块化+多代 → **无 PR 完整实现**（#53 只是前置重构）；仍待做；
- #3 D 剩余 → **可观测/来源查询已落（PR #57 → `a2ee10b`）**；`/expand` + 块头 id/seq 仍无人做；
- #4 slim → **已由 PR #14 合入完成**（`c8cd847`，596 测试绿）；
- #5 输入排队 → **已由 PR #55+#56 合入完成**（`1116b71` + `710c587`，583 测试绿）。

### 已取消（不再做）
双版本同任务集对照 → 转正；超长 JSONL 治理（zstd 归档）。

### 不搬（记录）
MITM 代理与 20+ 客户端适配、SQLite/MySQL 会话仓储、四个顶层工具（破坏 codemode 唯一工具）、模型主动 nudge 压缩（先不做）、多代 LSM 全量实现（先块化后按需高层折叠）；MIT 代码若照抄需评估署名条款。

### 已完成（留档，不再逐条展开）
- [x] `/context --source` 摘要原文查询 + 前置（PR #43 → `538468a`、PR #51 → `3678ed8`、PR #57 → `a2ee10b`；609 测试绿）：`cli/context_source.blood` `/context --source [词]` 只读回放当前 checkpoint 覆盖帧（按 `HistoryCut` 排重置前/首问/旧摘要/可见尾段），显示最多 8 条片段（每条 160 字节，对齐 UTF-8，标 seq 与工具声明/结果）；`seg` 搜索区分大小写；`/reset` 后 #43 的 `reset_through_seq` 边界生效；`slash_word_end` 统一切词。
- [x] session slim（PR #14 → `c8cd847`；596 测试绿）：`session/copy.blood` `SessionCopy`（valid_id、`.copy-` 临时目录、逐行校验源日志、只复制引用图片、`reissue` 重编 seq 保留原始字节/时间戳、replay 复验后 rename 发布）+ `session/slim.blood` `slim()`（`history_cut` 取最新 checkpoint、固定首问、尾段，checkpoint 带 `CheckpointScope{turn}` 续轮号，保留标题）+ `cli --slim <id>`（本地，输出 copied/history_turns/size_bytes/resume；无 checkpoint/缺图/坏日志 → 退出 1 零残留）；`recent_sessions` 跳过 `.copy-` 前缀。
- [x] 输入排队/回合中草稿可编辑（PR #55 → `1116b71` + PR #56 → `710c587`，含 #39；583 测试绿）：`cli/busy_input.blood`（按键→排队/编辑）、`cli/busy_view.blood`（单写者 BusyView 渲染草稿+正文/工具卡）、`cli/turn_input.blood`（按序队列，下一模型请求前 drain 写 user 帧）、`cli/engine.blood`（run_rounds 每轮 drain）；Enter 保留草稿、写盘成功才算消费、取消不丢。
- [x] B 大工具结果外置 + CAS blob（T-81，merge `e6f3610`，pass `sha=f1b4a26`；548 测试绿）：`session/blob.blood`（BLAKE3 CAS `~/.blood-code/blobs/<hex64>`、16384 阈值/2048 预览 UTF-8 边界、原子写、幂等去重）；live `history` 与 resume `history_from` 同函数外置，日志全文/CRC 不变、缺失回退原文。
- [x] 终端宽表格排版（T-69/T-71，merge `e72b4a7`）：`Line.table` 显式标记 + 超宽仍折 + 窄屏 key:value fallback；`fit_widths` 水填平 + 最小列宽 4。
- [x] 行内 code 太黑 + theme 对齐 fx（T-73 → T-75/T-77/T-79，merge `0ba507e`）：内置色板 = fx_dark/fx_light（code 纯前景无底色）；`theme: "fx-paper-light"` 读 `~/.fx/themes/*.json`（hex→truecolor/256、sibling 交换、回退 builtin）；raw 探测 CSI ?996n→997;1n/2n + probe 前移首绘前。
- [x] A 摘要质量（结构化模板 + 首条 user 保留）
- [x] D 的 /context（分项占用）
- [x] glob_files UTF-8 崩溃（seg_match 字节化）
- [x] T-56..T-61 VT 外观；glob/README/ISSUE 等见 git log
