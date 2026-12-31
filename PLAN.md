# fx → Blood 功能迁移：规划与施工文档

源规格：/Users/admin/Project/Zig/fx（Zig 版，commit 9c8d489bab，版本 0.0.17）。
目标仓库：本仓库 blood-code（github.com/tt67wq/blood-code）。工具链：blood 0.0.26。

## 1. 定性：功能迁移，不是源码翻译

fx 只当**行为规格**（跑它、抓输入输出、录回放夹具）；Blood 版按 Blood 习惯重设计，模块/类型/行数不对应。
保真四样：session 磁盘格式（自家 v2 JSONL crc32c，**不读 fx 旧会话**）、网关协议（SSE/chat completions）、CLI 交互、工具语义；不保真：内部划分、并发结构、测试代码、行数。

## 2. 已定决策

1. **不做 permissions**：full access 直跑；要加回时工具执行入口是唯一插入点。
2. **不做 MCP**；capability_search 一并省掉。**不做 fx ask**：澄清用回复文本。**不做回复语言校验**：靠提示词。
3. **codemode 只砍 QuickJS，保留 Lua**（vendor/lua FFI）；模型工具面只有 `codemode`，7 个内置工具全是沙箱内 tools.* 桥，协议层只一种 tool_call。
4. **HTTPS 用 pkg/http.tls**：unaudited，个人使用风险接受。
5. **功能迁移**：Zig 源码不逐行读，只当行为规格（见 §1）。
6. **配置根 `~/.blood-code`**：settings 沿用 fx schema（首次从 ~/.fx 拷贝）；夹具从 ~/.fx 取。
7. **不兼容 fx session 历史**：resume 只读自家 v2 JSONL，字段可演进。

## 3. 形态与包选型

CLI → agent 循环（`cli/engine.blood`，TurnEvent）→ gateway（http+SSE）；唯一模型工具 `codemode`（vendor/lua FFI）→ tools.* 桥 7 工具；session v2 JSONL crc32c；VT 纯终端（无参/make tui；全屏 TUI 已删 @1cd1012）；配置 `~/.blood-code/settings.json`（fx schema）。
现成包：http/http.tls、tui+terminal+ansi、std.sys.Process、walk/fuzzy/diff/regex/syntax/md 按需；compactor/profiles/recovery 并入相邻模块。

## 4. 风险与红线

- **Blood pre-alpha**：1.0 前不保兼容；`workspace.blood` 锁 toolchain（0.0.26），升级单独排期。
- **并发**：Blood 无隐藏引用计数，Channel/Shared 显式线性，不照抄 Zig 线程结构。
- **行为遗漏**：夹具没覆盖的边角会丢，自用中缺啥补啥；**会话数据**：写路径先过回放测试。
- **HashDoS**：模型/网络来的键用 `std.SecureMap`；**无权限门**：模型可直跑任意命令，个人机自担。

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
blood-code/            # 仓库根：PLAN.md fixtures/ Makefile bin/(gitignore)
  blood-code/          # workspace（workspace.blood 锁 toolchain + grants）
    lua/ config/ gateway/ session/ compactor/ bridge/ cli/ vt/   # cli=main/engine/vt/resume/prompt/loop；vt=LineState/status_line/事件渲染
    spike_http/ spike_tui/   # M0 探路存档
```

## 7. 里程碑台账

M0–M5 + T-16..T-159 完成（详情见 git log 与 .agents/tasks/）；当前 883 测试绿，blood 0.0.26。
已完成项见 §8 留档。

### 未完成

**中价值（产品）**

**中价值（质量基建）**

**vt.blood 结构优化（T-153..T-159 全部完成，方案见下）**

**存疑（部分已在 main，未关闭，待确认）**

### vt.blood 优化方案（2026-12-30）

诊断：`cli/vt.blood` 2508 行 / 96 函数 / 369 分支关键字；`VtContext` 24 字段（全文件 93 行引用）；直接 `Stdio.write_out` 29 处；输入循环 4 套（raw_loop / raw_edit_loop / raw_suggest_loop / cooked_loop）；大函数 dispatch_slash 274 行、raw_suggest_loop 238、vt_turn 116、raw_edit_loop 89、submit_slash_or_text 87、resume_into 78。复杂在「输出散、循环多、slash 巨型 match」，不在几何（vt/main.blood 不动）。

六步（每步先有验证兜底）：
- P0 验证基座：`scripts/tui_lab.py` 真 PTY 场景 + 静止等待 + 不变量 + tape 回放；`scripts/audit_writes.py` 直接写审计（白名单）。
- P1 VtOut 单一输出口：新建 `cli/vt_out.blood`，29 处 write_out → 0，测试可注入 sink。
- P2 输入循环合一：`step(state, event) -> [Cmd]` 纯函数 + 一个 driver，raw/cooked 共用；`submit_slash_or_text` 两个调用点合一。
- P3 slash 表驱动：`dispatch_slash` 274 → ≤60 行，每命令一个 handler。
- P4 拆文件：vt_session / vt_slash / vt_render / vt_editor_x / vt_resume；vt.blood ≤ 400 行。（2026-12-30 决定：VtContext 字段不拆——134 处构造点，收益低，只拆文件。）
- P5 差异绘制：`redraw_prompt` 只发变化行；trace 字节数当指标；空闲 0 字节。
  - 2026-12-30 落地：`vt.FramePainter`（vt/frame.blood）——同帧 0 字节、caret-only 只发光标、单逻辑行变化只重写变化行、首绘/行数变化走 block_render 整块；**多逻辑行（含 \n）文本变化仍整块重绘**（T-51 逐字节锁测试不可改）；`suggest_drive`/`bare_drive` 去 `wait_ns != 0` 空转重写；tui_lab `idle` 场景断言 1s 静默 0 字节。

验证方案借 fx（`/Users/admin/Project/Zig/fx`）：分层（纯函数测试 → tmux/pty Render Lab → FX_RECORD tape 回放 → 原生只作人证）；`waitForStableGrid`/quiescence 静止等待；analyzer 不变量；`audit-direct-writes.ts` 写点白名单；frame fixed-point + terminal diff。我们已有 843 测试 + `vt/fuzz_tests.blood` + `scripts/tui_golden.py`（3 静态场景）；缺静止等待、tape 回放、写点审计、缩放/流式场景、假网关驱真终端。

tape 回放：`BLOOD_CODE_RECORD=<path>` 录二进制 tape（头 magic + 帧 `(delta_ms, kind, payload)`；kind = stdout/stdin/resize/sigint/marker）；replay 把 stdout 帧喂给 VT 网格解析器（复用 tui_golden.py 的），resize 帧调 resize，逐帧/最终屏与 golden 比。用途 = 复现 bug、重构护栏、离线出 golden；不测输入逻辑、不是人类录屏、不是性能测试。

验收（每任务）：`blood check`；`BLOOD_NO_VERDICT_CACHE=1 blood test` ≥843 全绿；`blood lint` 实际警告 ≤76；`make build`；原 3 个 tui golden 逐字节不变。T-153/T-154 可并行；T-155→T-159 都动 vt.blood 必须串行。

不做：vt/main.blood 的几何（wrap/LineState/block_render）、markdown、theme。

## 8. 速查与活页

技术要点（踩坑沉淀，写代码前先看）：
- Lua FFI：lua_pcall→lua_pcallk(L,n,r,f,0,NULL)；luaL_newstate 作分配器
- http：http.tls 独立 add；SSE 走 HttpStream.open+next_sse；本地明文网关要 StreamConfig{allow_http,allow_private_ips}；SSE 尾块 choices 可能为空（usage）
- tui：包要 ffi: Ffi {}；main 提供 Host/Libc/ExitCleanup/terminal.HostSys/TermWakeCtlSys；测试用 tui.TestApp
- Blood 语法：Option<T>；无 as 用 .to_u64()；! 非 not；try { expr? } catch { _ => ... }；${...} 内不转义引号；切片 s[a..b]（view 要 .clone()）
- 测试：内存盘 provide { std.sim.SimDisk(), std.sys.SimFs, ... }；写文件走 std.sys.Fs.write_all；TempDir path() 无 ?；assert 不支持消息参数
- fuzz/性质测试（工具自带，T-131/132/133 已用 `(seed, mut t: std.Tape)`）：`blood test --seeds 0:32` / `--fuzz 30s` / `--replay bt1_…` / `--guard` / `--asan`；`test "x" (seed: u64, mut t: std.Tape)` 里 `t.pick(n)` / `t.draw<T>()` 自动 shrink；`pkg/verify` 的 `verify.property(seed:, trials:)` / `verify.compare` / `Model<S,A>`
- **conductor ownership**：`.agents/tasks/<id>/manifest.json` 的 `ownership` 一律写目录前缀（`blood-code/vt/`，不是 glob `**`）——`jev.py precheck` 用字面 `f.startswith(p)`，glob 不展开会误报越界；不连续路径列多个前缀
- 磁盘格式测试覆盖平铺+嵌套 JSON（ISSUE-1）；seal 入参=不含顶层闭括号的前缀；worker 自报校验不可信，conductor 独立复核
- **CRC 复核**：`payload_crc`=std.hash.crc32c（session/main.blood:4），`seal` 补唯一 `}`（:13）。整行 = `<payload>,"crc":"<8位小写hex>"}`；`i=line.rfind(b',"crc"')` → crc32c(line[:i])（不加 `}`）比 `int(j['crc'],16)`；禁止 json.dumps 重序列化；帧类型字段是顶层 `type` 非 `item_type`
- **Channel/Sink 线性契约（T-24）**：Sink 进 fork 必须在 job 内 `ch.sink()`；泵收尾用 `sink.release()` 非 `close()`（close 后 `into_vec` 掉尾字节）；`try_send` 的结果必须 match；join 泵之后再 `into_vec` 排干
- **假网关 cancel 坑（T-21）**：`Net.accept_nonblocking` 不查 cancel token；cancel 后 `Net.connect` poke 一下 listener 再 join；replies 末尾加 done 哨兵
- **Blood 闭包传参坑（T-22）**：多行块闭包 `{ x => { ... } }` 后不能再跟实参；捕获闭包不能 let 绑定；cancel 参数放闭包形参之前
- 测量教训：宽字符行比对以 raw 字节为权威；termios 恢复以子进程内 stty 为权威；流式判定用内容 hash 采样 + 长任务 ≥1.5s 窗
- codemode 预算头是 Lua `-- @options:`；macOS 无 timeout（python subprocess 包超时）；`rex window ls --json` 字段是 `label`；skill 发现只认 4 根（.claude/.agents skills）

### PR 台账（tt67wq/blood-code，2026-12-30）

- 2026-12-30：main 已 push 到 `6ec9abc`（843 测试绿）；本轮关闭 26 个「已在 main 实现」的 PR：#2 #4 #5 #6 #8 #11 #12 #15 #16 #17 #19 #22 #23 #24 #28 #29 #30 #36 #38 #41 #44 #47 #48 #49 #50 #51（逐单评论带 T/commit 依据，台账见 triage.md 末节）。余 open 18 单：#1 #3 #9 #10 #18 #21 #25 #26 #27 #31 #32 #33 #34 #35 #37 #40 #45 #46（候选/低价值，未实现）。
- 已闭（已被 main 取代）：#54（重复 B/T-81）、#52（重复 theme）、#20（重复窄表格）；#54 的 hardlink 防 TOCTOU / compactor 工具 ID 校验留作可选加固。
- 2026-12-29 巡检（T-89，表 `.agents/tasks/T-89/triage.md`）：关闭已在 main 的 8 个；高/中价值 23 + 存疑 2 录入「未完成」；低价值 9 个不入 PLAN。

### 已取消 / 不搬（记录）
- 已取消：双版本同任务集对照 → 转正；超长 JSONL 治理（zstd 归档）。
- 不搬：MITM 代理与 20+ 客户端适配、SQLite/MySQL 会话仓储、四个顶层工具（破坏 codemode 唯一工具）、模型主动 nudge 压缩（先不做）、多代 LSM 全量实现（先块化后按需高层折叠）；MIT 代码若照抄需评估署名条款。

### 已完成（留档）

- T-138 `a58ba4a`（808）：#49 `--stdin` 单轮消息（`Args.stdin`；与位置消息/`--list`/`--slim` 冲突 BadArgs，可与 `--resume <id>` 组合；stdin `from_utf8_lossy`，空白→NoMessage；usage 抽 `USAGE`）+8 测试。
- T-140 `6f6d857`（816）：#24 `Log.open_existing` 单读字节，非空且末字节非 `\n` → `BadLine{line=完整行数+1}`（`replay` 只读路径不变）+4 测试。
- T-159 `03d08b8`（883）：P5 帧差绘制 + 空闲零写 —— `vt.FramePainter`（frame.blood 207 行）+ `redraw_prompt_diff`；suggest_drive/bare_drive 每 tick 走帧差；tui_lab `idle` 场景（`idle MS`/`assert_quiet` 步）；`vt/frame_tests.blood` 8 条 + `cli/vt_frame_tests.blood` 2 条。
- T-158 `13d3bec`（872）：P4 vt.blood 拆 5 同包模块（vt.blood 2848→99 行，纯搬家；符号集 135→135、旧行 0 缺失）；`vt_structure_tests.blood` 2 条守卫（vt.blood ≤400 行、5 模块存在）。
- T-157 `e5dc9a4`（870）：P3 dispatch_slash 表驱动 —— 268 → 46 行分发器 + 15 个 `slash_*` handler；`vt_slash_tests.blood` 6 条。
- T-156 `9564e36`（864）：P2 输入循环合一 —— 纯 `input_step(st, ev) -> Vec<InputCmd>` + `input_advance`；`run_input_loop(mode, …, cooked_callback)` 一个 driver（bare_drive/cooked_drive/suggest_drive）；cooked 两处 `submit_slash_or_text` 合 `cooked_submit_line`；`vt_input_tests.blood` 12 条。
- T-155 `25de5f9`（852）：P1 VtOut 单一输出口 —— `cli/vt_out.blood`（VtSink Live/Capture；`VtOut.live()` 默认；write_bytes/write_str `?`、*_ignore 吞错；capture 测试面 priv）；`vt.blood` 38 处直写清零（ctx.out 注入 + *_to 变体），audit 69→33 sites（白名单删 vt.blood 10 条）；+9 测试。
- T-153 `1e39618`（843）：P0 验证基座① —— `scripts/tui_lab.py` 真 PTY lab（6 场景 help/resume-empty/compact-empty/help-resize/unknown-slash/type-no-enter；静止等待 wait_stable；tape `BCTP\x01` 录制 + `--replay` 离线回放 + 屏等硬断言；`--record/--list/--scenario/--bin`）；`scripts/test_tui_lab.py` 48 条；`fixtures/tui_lab/`；Makefile tui-lab/tui-lab-test/audit/audit-test。
- T-154 `469c65c`（843）：P0 验证基座② —— `scripts/audit_writes.py` 终端直接写审计（8 种 Stdio 写 primitive，跳过 `*_tests.blood`/`spike_*`，`.blood` 缓存目录不误扫）；`scripts/audit_writes_allowlist.json` 22 条 file+function 锁住当前 69 处写点；`scripts/test_audit_writes.py` 20 条。
- T-152 `041d2e9`（843）：flaky 根治（vt 侧）—— `vt_test_port(tag)` 同款 pid 槽 + 探绑；`vt_tests.blood` 39 处硬编码端口清零（并发 2×3 轮 181/181 绿）。
- T-150 `e1ba91d`（843）：#41 Ctrl+G 外部编辑器 —— `ExternalEdit` 键位（legacy 0x07/kitty g+CTRL，busy 吞掉）；`editor_core` 抽出与 `/editor` 共用；真 tty 退 raw→编辑器→重进 raw 回填不提交；+5 测试。
- T-151 `93e316e`（838）：flaky 根治（engine 侧）—— `test_port(tag)` 按 pid 取端口槽 + 探绑顺延；`engine_tests.blood` 56 处硬编码端口清零（并发 2×3 轮 61/61 绿）；`vt_tests.blood` 39 处待 T-150 后处理。
- T-149 `32ca325`（838）：真终端 golden —— `scripts/tui_golden.py`（pty 起 `bin/blood-code` + 最小 VT 屏解析）比对 `fixtures/tui_golden/{help,resume-empty,compact-empty}.txt`；`make tui-golden`。
- T-148 `5c57c36`（838）：flaky 治理 —— 8 个假网关端口被两测试共用（并发 bind 撞车→IoError），vt 侧改 41000–41007 全局唯一；确定性复现+3 轮整跑绿（`flaky.md`）。
- T-147 `a4ce050`（829）：#51 `/resume --find <词>` 按标题/首问筛（ASCII 大小写不敏感、中文原样、取前 20、pick 只含命中）；`resume_list_rows` 抽出复用；+4 测试。
- T-146 `cbdedfc`（838）：#36 `--fork <id> [--turn <n>]`（`session/fork.blood` 走 SessionCopy；turn n 须末帧为 assistant 文本；stdout 只打新 id）；+9 测试。
- T-144 `1e3760e`（825）：#50 `/compact <说明>`：`Action.Compact{focus}`；`summarize_prompt_with_anchor(..., focus="")` 锚点后材料前插「本次保留重点」块（focus 空逐字节不变）；`compact_now`/`maybe_compact` 透传；+4 测试。
- T-145 `4e776fd`（821）：`make probe` 复测盘：`scripts/probe.py`（parse 指标 / run 跑固定任务写 `.agents/probes/`）+ `scripts/test_probe.py` 7 条 + `make probe/probe-test`（无图：单轮 CLI 不支持附图）。
- T-143 `f177e49`（821）：#38 `--continue ["一句话"]`；`continue_id(home,cwd)` 取 cwd 下 mtime 最新且 `open_existing` 通过的会话（跳过坏行/缺换行）；冲突 `--resume/--list/--slim/--stdin` → BadArgs；+4 测试。
- T-142 `77bf371`（817）：#8 补完：VT `/resume` 候选行 title 优先、回落 preview（同 `session_rows` 规则）+1 测试。
- T-141 `2de869f`（812）：#8 `SessionInfo.title`；`preview_and_title` 单次 replay 同取首问+标题；`session_rows`/`--list` 表头 → `TITLE`，标题优先回落 preview +4 测试。
- T-139 `2545e72`（800）：#11 摘要材料 tool 消息带 `tool_call_id:` 行；模板加 `## 任务进展`（五→六小节）；`push_summary_template`/`push_summary_materials` 抽公共 helper 消掉 T-126 两处 prompt 复制。
- T-137 `73d7f77`（800）：静默失败审计（`audit.md` 80 处逐条定性 S=74/F=6/X=0）；6 处 T-130 类 `?? ""` 吞非法 UTF-8 改 `from_utf8_lossy`（take_line/cooked EOF×2/busy 粘贴/Editor 粘贴/overflow_400）+5 回归；20 处 `catch { _ =>` 加注。高价值区清空。
- T-136 `df23d90`（795）：user 行 rail 与 ` you #N ` 徽标间改两空格（`user_line`）；`vt/fuzz_tests.blood` t131 checker 对极窄列（usable<11 徽标折行）改字符守恒 + 宽度上界，cols=0 仍逐字节。
- T-134 `dbbcf84`（795）：compactor 纯函数性质测试（`compactor/fuzz_tests.blood` 7 条 tape 测试，tests-only）：触发点/估算/plan 不变量/锚点 prompt 剥离后逐字节等价。
- T-135 `5e34d41`（788）：SSE 分片 + tool_call JSON fuzz（`gateway/fuzz_tests.blood` + `cli/fuzz_tests.blood` 6 条 tape 测试，tests-only）：三面分片等价、随机 chunk JSON、arguments 分片重组、`script_of` 随机 JSON、`tool_calls_array` 往返。
- T-133 `9b49976`（782）：Lua 沙箱 fuzz（`lua/fuzz_tests.blood` 10 条 tape 测试，tests-only）：随机脚本字节、text 1MiB 多字节边界、tools.call 桥垃圾/超大回复、watch 中断。
- T-131 `1f81ac7`（772）：vt 渲染 fuzz + LineState 性质测试（`vt/fuzz_tests.blood` 10 条 tape 测试）；**修真 bug**：ESC 后接非 ASCII 时 `i+2` 切片落进 UTF-8 中间 → 只吞 ESC（`wrap_with_pad`/`clip_vis`/`wrap_user`/`vis_width`/`wrap_vis` 五处）。
- T-132 `719d0f3`（762）：session v2 JSONL fuzz —— `session/fuzz_tests.blood` 8 条 tape 性质测试（tests-only）：seal/crc 往返、随机字节/翻 bit/逐字节截断/重排混垃圾、写读字节幂等（MemFs+Fixed 钟）、blocks 折叠 ≤4 覆盖连续 id 唯一。
- T-130 `3b8dfcc`（754）：`lua/host.blood` `stack_str` 非法 UTF-8 改 `std.text.from_utf8_lossy`（U+FFFD），不再静默吞 `text()` 输出（T-129 复测挖出）。
- T-128 `6150bbd`（751）：user content 尾附 `[attached images: <abs…>]`（wire = 落盘帧；屏幕行与自动标题仍原文）。
- T-127 `a5c10ac`（749）：SYSTEM_PROMPT [3] 写明轮次代价 + 批量脚本示例 + grep 优先 / 分段读 + 一条 shell 跑多条校验。
- T-126 `eace338`（748）：压缩链四项（无 window 时 `auto_compact_tokens` 当预算；折叠阈值 4096→16384；任务锚点进摘要/折叠 prompt；offload 后 covers 对齐）。
- T-125 `610ceed`（744）：终端视觉分层（▎/┊ 竖条、`blood-code:` bold+accent、答案前空行、预览 4 行/70 列、`Line.role`）。
- T-124 `6825fbd`（727）：#17 子进程分段等待+双管排空、#22 Lua text 1 MiB 按 join 后精确计、#29 `image_mime` 嗅探、#28 拒写末端软链。
- T-123 `fea1acc`（719）：`/context` 并进 `/status`（7 行 + `context: used/window/budget (pct)`）；旧命令留隐藏别名。
- T-122 `c7e6996`（715）：#48 失败尾段 8192B、#4 续聊图片、#5 图片计入保留预算、#2 首帧 JSON 转义。
- T-120 `4e4c43c`（701）：#6 read_file 末尾完整 UTF-8（`utf8_rewind_incomplete`）。
- T-118 `7a55c29`（698）：压缩触发校准到实测 prompt_tokens；footer `compact@` 显示真实触发点。
- T-116 `fd83eae`（690）：#30 取消工具批次补未执行结果帧。
- T-113 `fae921e`（681）：工具卡片头宽度饱和减法（长工具名不再下溢）。
- T-112 `0b7b10d`（688）：#23/#16 截断/断流门禁（`finish_reason=length` sticky，不执行工具）。
- T-110 `61cec9e`（679）：#19 围栏标题下溢（饱和减法）。
- T-108 `328bd44`（678）：#15 粘贴新图片避让历史槽位（`clipboard_image_slot`）。
- T-106 `37ec289`（676）：会话内 `/resume` 重绘最近 20 条（`RESUME_REDRAW_MAX`）。
- T-102/T-104 `2cfb982`（672）：`--list` 加 WORKSPACE 列（session_created 首帧 cwd）。
- T-97 `2eee9e9`（670）：#47 `read_file {offset, limit}` + `next_offset` 续读。
- T-99 `0bc8afb`（659）：Chat Completions 流式超时（idle 60s，不再 60s 切断长思考）。
- T-96 `1121664`（658）：ISSUE-6 误判中断（看取消令牌，不嗅输出串）。
- T-94 `ed6dde3`（656）：#44 中断保存已显示回复（partial 拼接）。
- T-92 `4e60fda`（652）：`/copy` 写临时 md + 路径进剪贴板。
- T-90 `1cfd51a`（648）：`--model <name>` 参数（known_models 校验 + effort 前置校验）。
- T-87 `e6d10f1`：`/expand` + 块 id（`[conversation summary] b{id} seq from..to`）。
- T-83 `6784804` / T-85 `e2526ad`：摘要块化（SummaryBlock）+ 多代折叠（>4 块或 >4KiB 折 level+1）。
- PR #43/#51/#57 `a2ee10b`：`/context --source` 原文查询 + `reset_through_seq` + `slash_word_end` 切词。
- PR #14 `c8cd847`：`--slim <id>`（SessionCopy 复制首问+最新块+尾段）。
- PR #55 `1116b71` + #56 `710c587`（含 #39）：回合中草稿/排队（Enter 排队，下一模型请求前 drain）。
- T-81 `e6f3610`：大工具结果外置 BLAKE3 CAS（>16384 外置，2KB 预览+路径；缺 blob 回退原文）。
- T-69/T-71 `e72b4a7`：宽表格排版（`Line.table` + `fit_widths` + 窄屏 key:value 回退）。
- T-73→T-79 `0ba507e`：theme 对齐 fx（fx_dark/fx_light 色板、`~/.fx/themes/*.json`、996n 探测）。
- 更早（T-16..T-61 等）：摘要质量模板 + 首条 user 保留、`/context`、glob_files UTF-8 崩溃修复、VT 外观 — 细节见 git log。
